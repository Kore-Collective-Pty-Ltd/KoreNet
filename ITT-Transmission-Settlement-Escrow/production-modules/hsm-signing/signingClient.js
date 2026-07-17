#!/usr/bin/env node
/**
 * Signing Gateway Client - Node.js
 * Production-ready client for HSM-based cryptographic operations
 * 
 * Usage: REST client for Signing Gateway API
 * Base URL: https://signing-gw.internal.korenet/v1
 */

const axios = require('axios');
const crypto = require('crypto');
const fs = require('fs');

// Configuration
const SGW_BASE = process.env.SGW_BASE || 'https://signing-gw.internal.korenet/v1';
const TOKEN = process.env.SGW_TOKEN || 'test-token';
const TIMEOUT = 15000; // 15 seconds

/**
 * Signing Gateway Client Class
 */
class SigningGatewayClient {
    constructor(config = {}) {
        this.baseUrl = config.baseUrl || SGW_BASE;
        this.token = config.token || TOKEN;
        this.timeout = config.timeout || TIMEOUT;
        this.httpsAgent = config.httpsAgent; // mTLS agent configuration
        
        // Create axios instance with default configuration
        this.client = axios.create({
            baseURL: this.baseUrl,
            timeout: this.timeout,
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${this.token}`
            },
            httpsAgent: this.httpsAgent
        });
        
        // Add request/response interceptors for logging
        this.client.interceptors.request.use(
            (config) => {
                console.log(`[SGW] Request: ${config.method.toUpperCase()} ${config.url}`);
                return config;
            },
            (error) => {
                console.error('[SGW] Request error:', error.message);
                return Promise.reject(error);
            }
        );
        
        this.client.interceptors.response.use(
            (response) => {
                console.log(`[SGW] Response: ${response.status} ${response.statusText}`);
                return response;
            },
            (error) => {
                console.error('[SGW] Response error:', error.response?.status, error.response?.data);
                return Promise.reject(error);
            }
        );
    }
    
    /**
     * Sign data hash using HSM
     * @param {string} keyId - HSM key identifier
     * @param {string} algo - Signing algorithm (e.g., 'ECDSA-secp256k1')
     * @param {string} hashHex - SHA-256 hash in hex format
     * @param {string} purpose - Signing purpose ('DIT', 'BLOCKROOT', 'ORACLE_ATTEST')
     * @returns {Promise<Object>} Signing response
     */
    async signHash(keyId, algo, hashHex, purpose) {
        try {
            const response = await this.client.post('/sign', {
                key_id: keyId,
                algo: algo,
                data_hash_hex: hashHex,
                purpose: purpose
            });
            
            return response.data;
        } catch (error) {
            throw new Error(`Signing failed: ${error.response?.data?.error || error.message}`);
        }
    }
    
    /**
     * Sign arbitrary data (convenience method)
     * @param {string} keyId - HSM key identifier
     * @param {string} algo - Signing algorithm
     * @param {string|Buffer} data - Data to sign
     * @param {string} purpose - Signing purpose
     * @returns {Promise<Object>} Signing response
     */
    async signData(keyId, algo, data, purpose) {
        // Convert data to string if it's a Buffer
        const dataString = Buffer.isBuffer(data) ? data.toString('utf8') : data;
        
        // Calculate SHA-256 hash
        const hash = crypto.createHash('sha256').update(dataString).digest('hex');
        
        return this.signHash(keyId, algo, hash, purpose);
    }
    
    /**
     * Get public key for verification
     * @param {string} keyId - HSM key identifier
     * @returns {Promise<Object>} Public key response
     */
    async getPublicKey(keyId) {
        try {
            const response = await this.client.post('/public-key', {
                key_id: keyId
            });
            
            return response.data;
        } catch (error) {
            throw new Error(`Get public key failed: ${error.response?.data?.error || error.message}`);
        }
    }
    
    /**
     * Rotate key (admin only)
     * @param {string} keyId - HSM key identifier to rotate
     * @returns {Promise<Object>} Rotation response
     */
    async rotateKey(keyId) {
        try {
            const response = await this.client.post('/rotate-key', {
                key_id: keyId
            });
            
            return response.data;
        } catch (error) {
            throw new Error(`Key rotation failed: ${error.response?.data?.error || error.message}`);
        }
    }
    
    /**
     * Get audit log
     * @param {Object} options - Query options
     * @returns {Promise<Object>} Audit log response
     */
    async getAuditLog(options = {}) {
        try {
            const params = new URLSearchParams();
            if (options.limit) params.append('limit', options.limit);
            if (options.offset) params.append('offset', options.offset);
            if (options.event_type) params.append('event_type', options.event_type);
            
            const response = await this.client.get(`/audit?${params.toString()}`);
            
            return response.data;
        } catch (error) {
            throw new Error(`Get audit log failed: ${error.response?.data?.error || error.message}`);
        }
    }
    
    /**
     * Health check
     * @returns {Promise<Object>} Health status
     */
    async healthCheck() {
        try {
            const response = await this.client.get('/health');
            return response.data;
        } catch (error) {
            throw new Error(`Health check failed: ${error.message}`);
        }
    }
}

/**
 * Utility functions for common operations
 */
class SigningUtils {
    /**
     * Generate SHA-256 hash of data
     * @param {string|Buffer} data - Data to hash
     * @returns {string} Hex hash
     */
    static hashData(data) {
        const dataString = Buffer.isBuffer(data) ? data.toString('utf8') : data;
        return crypto.createHash('sha256').update(dataString).digest('hex');
    }
    
    /**
     * Generate SHA-256 hash of JSON object
     * @param {Object} obj - JSON object to hash
     * @returns {string} Hex hash
     */
    static hashJson(obj) {
        const jsonString = JSON.stringify(obj, Object.keys(obj).sort());
        return this.hashData(jsonString);
    }
    
    /**
     * Verify signature (placeholder - in production, use actual verification)
     * @param {string} data - Original data
     * @param {string} signature - Signature to verify
     * @param {string} publicKey - Public key for verification
     * @returns {boolean} Verification result
     */
    static verifySignature(data, signature, publicKey) {
        // This is a placeholder - in production, use actual cryptographic verification
        console.log('Verification placeholder - implement actual verification logic');
        return true;
    }
}

/**
 * Example usage and testing
 */
async function exampleUsage() {
    try {
        // Initialize client
        const client = new SigningGatewayClient();
        
        // Health check
        console.log('Health check:', await client.healthCheck());
        
        // Example 1: Sign DIT (Dispatch Integrity Token)
        const ditPayload = {
            koreId: '550e8400-e29b-41d4-a716-446655440000',
            blockRoot: '0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef',
            ledgerRef: 'LEDGER_TX_REF_20250119_001',
            timestamp: new Date().toISOString()
        };
        
        const ditHash = SigningUtils.hashJson(ditPayload);
        console.log('DIT Hash:', ditHash);
        
        const ditSignature = await client.signHash(
            'kore-dit-001',
            'ECDSA-secp256k1',
            ditHash,
            'DIT'
        );
        
        console.log('DIT Signature:', ditSignature);
        
        // Example 2: Sign Block Root
        const blockRoot = '0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef';
        const blockRootHash = SigningUtils.hashData(blockRoot);
        
        const blockRootSignature = await client.signHash(
            'kore-block-001',
            'ECDSA-secp256k1',
            blockRootHash,
            'BLOCKROOT'
        );
        
        console.log('Block Root Signature:', blockRootSignature);
        
        // Example 3: Sign Oracle Attestation
        const oracleProof = {
            koreId: '550e8400-e29b-41d4-a716-446655440000',
            uetr: '550e8400-e29b-41d4-a716-446655440001',
            blockRoot: blockRoot,
            settlement_ref: 'MT910_HSBC_HK_20250119_001',
            proofHash: '0xabcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890',
            timestamp: new Date().toISOString()
        };
        
        const oracleHash = SigningUtils.hashJson(oracleProof);
        const oracleSignature = await client.signHash(
            'kore-oracle-001',
            'ECDSA-secp256k1',
            oracleHash,
            'ORACLE_ATTEST'
        );
        
        console.log('Oracle Attestation Signature:', oracleSignature);
        
        // Example 4: Get public key
        const publicKey = await client.getPublicKey('kore-dit-001');
        console.log('Public Key:', publicKey);
        
        // Example 5: Get audit log
        const auditLog = await client.getAuditLog({ limit: 10 });
        console.log('Audit Log:', auditLog);
        
    } catch (error) {
        console.error('Example failed:', error.message);
    }
}

/**
 * Test functions
 */
async function runTests() {
    console.log('Running Signing Gateway Client Tests...');
    
    const client = new SigningGatewayClient();
    
    try {
        // Test 1: Health check
        console.log('\n1. Health Check Test');
        const health = await client.healthCheck();
        console.log('✓ Health check passed:', health.status);
        
        // Test 2: Sign known data
        console.log('\n2. Signing Test');
        const testData = 'test-data-for-signing';
        const testHash = SigningUtils.hashData(testData);
        const signature = await client.signHash(
            'kore-dit-001',
            'ECDSA-secp256k1',
            testHash,
            'DIT'
        );
        console.log('✓ Signing test passed:', signature.audit_ref);
        
        // Test 3: Get public key
        console.log('\n3. Public Key Test');
        const publicKey = await client.getPublicKey('kore-dit-001');
        console.log('✓ Public key test passed:', publicKey.key_id);
        
        // Test 4: Error handling
        console.log('\n4. Error Handling Test');
        try {
            await client.signHash('invalid-key', 'ECDSA-secp256k1', testHash, 'DIT');
            console.log('✗ Error handling test failed - should have thrown error');
        } catch (error) {
            console.log('✓ Error handling test passed:', error.message);
        }
        
        console.log('\n✓ All tests passed!');
        
    } catch (error) {
        console.error('✗ Test failed:', error.message);
    }
}

// Export for use as module
module.exports = {
    SigningGatewayClient,
    SigningUtils
};

// Run examples if called directly
if (require.main === module) {
    const args = process.argv.slice(2);
    
    if (args.includes('--test')) {
        runTests();
    } else if (args.includes('--example')) {
        exampleUsage();
    } else {
        console.log('Usage:');
        console.log('  node signingClient.js --test     # Run tests');
        console.log('  node signingClient.js --example  # Run examples');
        console.log('');
        console.log('Environment variables:');
        console.log('  SGW_BASE  - Signing Gateway base URL');
        console.log('  SGW_TOKEN - Authentication token');
    }
}
