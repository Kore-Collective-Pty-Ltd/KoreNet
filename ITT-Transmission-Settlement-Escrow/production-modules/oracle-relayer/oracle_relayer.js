#!/usr/bin/env node
/**
 * Oracle Relayer - KoreNet Production Implementation
 * 
 * This relayer listens to settlement callbacks (BankBridge), validates signature,
 * persists proof, requests Signing Gateway attestation, and relays to on-chain
 * oracle signer (a relayer service that sends the transaction using a protected
 * key or multisig).
 * 
 * Environment Variables:
 *   PORT - server port
 *   KORENET_API - internal API base to persist payments
 *   SIGN_GW - signing gateway base url
 *   SIGN_GW_TOKEN - bearer token for signing gateway
 *   ORACLE_RELAYER_ENDPOINT - internal relayer that executes on-chain txs
 *   ORACLE_RELAYER_TOKEN - bearer for relayer
 *   TRUSTED_BANK_PUBKEY - bankbridge public key (PEM) for signature verification
 *   MAX_RETRIES - default 5
 *   LOG_LEVEL - logging level (debug, info, warn, error)
 *   AUDIT_LOG_ENDPOINT - endpoint for audit logging
 */

const express = require('express');
const bodyParser = require('body-parser');
const axios = require('axios');
const crypto = require('crypto');
const fs = require('fs');
const { promisify } = require('util');
const winston = require('winston');
const rateLimit = require('express-rate-limit');
const helmet = require('helmet');
const compression = require('compression');

// Configure logging
const logger = winston.createLogger({
  level: process.env.LOG_LEVEL || 'info',
  format: winston.format.combine(
    winston.format.timestamp(),
    winston.format.errors({ stack: true }),
    winston.format.json()
  ),
  defaultMeta: { service: 'oracle-relayer' },
  transports: [
    new winston.transports.Console(),
    new winston.transports.File({ filename: 'oracle-relayer.log' })
  ]
});

// Configuration
const PORT = process.env.PORT || 3000;
const KORENET_API = process.env.KORENET_API;
const SIGN_GW = process.env.SIGN_GW;
const SIGN_GW_TOKEN = process.env.SIGN_GW_TOKEN;
const ORACLE_RELAYER_ENDPOINT = process.env.ORACLE_RELAYER_ENDPOINT;
const ORACLE_RELAYER_TOKEN = process.env.ORACLE_RELAYER_TOKEN;
const TRUSTED_BANK_PUBKEY = process.env.TRUSTED_BANK_PUBKEY;
const MAX_RETRIES = parseInt(process.env.MAX_RETRIES) || 5;
const AUDIT_LOG_ENDPOINT = process.env.AUDIT_LOG_ENDPOINT;

// Validate required environment variables
const requiredEnvVars = [
  'KORENET_API', 'SIGN_GW', 'SIGN_GW_TOKEN', 'ORACLE_RELAYER_ENDPOINT',
  'ORACLE_RELAYER_TOKEN', 'TRUSTED_BANK_PUBKEY'
];

for (const envVar of requiredEnvVars) {
  if (!process.env[envVar]) {
    logger.error(`Missing required environment variable: ${envVar}`);
    process.exit(1);
  }
}

// Initialize Express app
const app = express();

// Security middleware
app.use(helmet({
  contentSecurityPolicy: false, // Disable for API
  hsts: {
    maxAge: 31536000,
    includeSubDomains: true,
    preload: true
  }
}));

app.use(compression());
app.use(bodyParser.json({ limit: '1mb' }));

// Rate limiting
const limiter = rateLimit({
  windowMs: 15 * 60 * 1000, // 15 minutes
  max: 100, // limit each IP to 100 requests per windowMs
  message: {
    error: 'RATE_LIMIT_EXCEEDED',
    message: 'Too many requests from this IP, please try again later.'
  },
  standardHeaders: true,
  legacyHeaders: false
});

app.use(limiter);

// Request logging middleware
app.use((req, res, next) => {
  logger.info('Incoming request', {
    method: req.method,
    url: req.url,
    ip: req.ip,
    userAgent: req.get('User-Agent')
  });
  next();
});

// Utility functions
function loadPubKey() {
  if (!TRUSTED_BANK_PUBKEY) {
    throw new Error('TRUSTED_BANK_PUBKEY not set');
  }
  if (TRUSTED_BANK_PUBKEY.startsWith('-----BEGIN')) {
    return TRUSTED_BANK_PUBKEY;
  }
  return fs.readFileSync(TRUSTED_BANK_PUBKEY, 'utf8');
}

function verifySignature(pubkeyPem, payload, signatureHex) {
  try {
    const verifier = crypto.createVerify('SHA256');
    verifier.update(payload);
    verifier.end();
    const sig = Buffer.from(signatureHex, 'hex');
    return verifier.verify(pubkeyPem, sig);
  } catch (error) {
    logger.error('Signature verification error', { error: error.message });
    return false;
  }
}

async function signWithGateway(hashHex, retryCount = 0) {
  try {
    const res = await axios.post(`${SIGN_GW}/sign`, {
      key_id: 'kore-oracle-001',
      algo: 'ECDSA-secp256k1',
      data_hash_hex: hashHex,
      purpose: 'ORACLE_ATTEST'
    }, {
      headers: { Authorization: `Bearer ${SIGN_GW_TOKEN}` },
      timeout: 30000,
      httpsAgent: undefined // mTLS agent should be injected by runtime in production
    });
    
    logger.info('Signing gateway response', {
      key_id: res.data.key_id,
      audit_ref: res.data.audit_ref,
      signed_at: res.data.signed_at
    });
    
    return res.data;
  } catch (error) {
    if (retryCount < MAX_RETRIES && error.response?.status >= 500) {
      logger.warn('Signing gateway error, retrying', {
        attempt: retryCount + 1,
        error: error.message
      });
      await new Promise(resolve => setTimeout(resolve, Math.pow(2, retryCount) * 1000));
      return signWithGateway(hashHex, retryCount + 1);
    }
    throw error;
  }
}

async function relayOnChain(koreId, oracleProof, signatureHex, retryCount = 0) {
  try {
    const res = await axios.post(`${ORACLE_RELAYER_ENDPOINT}/relay`, {
      koreId,
      oracleProof,
      signature: signatureHex
    }, {
      headers: { Authorization: `Bearer ${ORACLE_RELAYER_TOKEN}` },
      timeout: 60000
    });
    
    logger.info('On-chain relay response', {
      koreId,
      transactionHash: res.data.transactionHash,
      blockNumber: res.data.blockNumber
    });
    
    return res.data;
  } catch (error) {
    if (retryCount < MAX_RETRIES && error.response?.status >= 500) {
      logger.warn('On-chain relay error, retrying', {
        attempt: retryCount + 1,
        error: error.message
      });
      await new Promise(resolve => setTimeout(resolve, Math.pow(2, retryCount) * 1000));
      return relayOnChain(koreId, oracleProof, signatureHex, retryCount + 1);
    }
    throw error;
  }
}

async function persistSettlement(koreId, payload) {
  try {
    await axios.post(`${KORENET_API}/payments/${koreId}/settlement`, payload, {
      timeout: 10000,
      headers: {
        'Content-Type': 'application/json'
      }
    });
    
    logger.info('Settlement persisted', { koreId, settlement_ref: payload.settlement_ref });
  } catch (error) {
    logger.error('Failed to persist settlement', {
      koreId,
      error: error.message,
      response: error.response?.data
    });
    throw error;
  }
}

async function findKoreIdByUetr(uetr) {
  try {
    const res = await axios.get(`${KORENET_API}/payments?uetr=${uetr}`, {
      timeout: 10000
    });
    
    if (res.data && res.data.length === 1) {
      return res.data[0].kore_id;
    }
    return null;
  } catch (error) {
    logger.error('Failed to find koreId by UETR', {
      uetr,
      error: error.message
    });
    return null;
  }
}

async function getPaymentDetails(koreId) {
  try {
    const res = await axios.get(`${KORENET_API}/payments/${koreId}`, {
      timeout: 10000
    });
    return res.data;
  } catch (error) {
    logger.error('Failed to get payment details', {
      koreId,
      error: error.message
    });
    throw error;
  }
}

async function createGCase(rawData, reason) {
  try {
    await axios.post(`${KORENET_API}/gcase`, {
      raw: rawData,
      reason: reason,
      created_at: new Date().toISOString(),
      status: 'OPEN'
    }, {
      timeout: 10000
    });
    
    logger.warn('GCase created', { reason, rawData: { uetr: rawData.uetr, settlement_ref: rawData.settlement_ref } });
  } catch (error) {
    logger.error('Failed to create GCase', {
      reason,
      error: error.message
    });
  }
}

async function logAuditEvent(eventType, details) {
  if (!AUDIT_LOG_ENDPOINT) return;
  
  try {
    await axios.post(AUDIT_LOG_ENDPOINT, {
      event_type: eventType,
      details: details,
      timestamp: new Date().toISOString(),
      service: 'oracle-relayer'
    }, {
      timeout: 5000
    });
  } catch (error) {
    logger.error('Failed to log audit event', {
      eventType,
      error: error.message
    });
  }
}

// Health check endpoint
app.get('/health', (req, res) => {
  res.json({
    status: 'healthy',
    timestamp: new Date().toISOString(),
    version: '1.0.0',
    uptime: process.uptime()
  });
});

// Main settlement callback endpoint
app.post('/settlement-callback', async (req, res) => {
  const requestId = crypto.randomUUID();
  const startTime = Date.now();
  
  try {
    const body = req.body;
    
    // Log incoming request
    logger.info('Processing settlement callback', {
      requestId,
      koreId: body.koreId,
      uetr: body.uetr,
      settlement_ref: body.settlement_ref
    });
    
    // Validate required fields
    const requiredFields = ['raw_swift', 'signature', 'amount', 'currency', 'settled_at'];
    const missingFields = requiredFields.filter(field => !body[field]);
    
    if (missingFields.length > 0) {
      logger.error('Missing required fields', { requestId, missingFields });
      return res.status(400).json({
        error: 'MISSING_REQUIRED_FIELDS',
        message: `Missing required fields: ${missingFields.join(', ')}`,
        requestId
      });
    }
    
    const { raw_swift, signature, uetr, settlement_ref, amount, currency, settled_at } = body;
    
    // 1) Verify signature
    const pub = loadPubKey();
    const toVerify = raw_swift + (settlement_ref || '');
    
    if (!verifySignature(pub, toVerify, signature)) {
      logger.error('Invalid signature', { requestId, settlement_ref });
      await logAuditEvent('SIGNATURE_VERIFICATION_FAILED', {
        requestId,
        settlement_ref,
        uetr
      });
      
      return res.status(401).json({
        error: 'INVALID_SIGNATURE',
        message: 'Signature verification failed',
        requestId
      });
    }
    
    // 2) Compute proof hash
    const proofHash = crypto.createHash('sha256')
      .update(raw_swift + (settlement_ref || ''))
      .digest('hex');
    
    // 3) Find koreId
    let koreId = body.koreId || null;
    if (!koreId && uetr) {
      koreId = await findKoreIdByUetr(uetr);
    }
    
    if (!koreId) {
      // Fallback heuristics can be added here (amount+account+date)
      // For now, escalate to GCase
      await createGCase(body, 'no_koreid');
      
      logger.warn('No koreId found, escalated to GCase', {
        requestId,
        uetr,
        settlement_ref
      });
      
      return res.status(202).json({
        status: 'escalated',
        reason: 'no_koreid',
        requestId
      });
    }
    
    // 4) Persist settlement
    await persistSettlement(koreId, {
      settlement_ref,
      status: 'SETTLED',
      proof_hash: proofHash,
      settled_at,
      amount,
      currency
    });
    
    // 5) Build oracle proof
    const paymentDetails = await getPaymentDetails(koreId);
    const blockRoot = paymentDetails.block_root;
    
    const oracleProof = {
      koreId,
      uetr,
      blockRoot,
      settlement_ref,
      proofHash,
      settled_at,
      amount,
      currency,
      timestamp: new Date().toISOString()
    };
    
    // 6) Request signing gateway to sign sha256(JSON(oracleProof))
    const proofDigest = crypto.createHash('sha256')
      .update(JSON.stringify(oracleProof))
      .digest('hex');
    
    const signResp = await signWithGateway(proofDigest);
    
    // 7) Relay to on-chain relayer
    const relayResp = await relayOnChain(koreId, oracleProof, signResp.signature_hex);
    
    // 8) Update payment record with oracle proof hash
    await axios.patch(`${KORENET_API}/payments/${koreId}`, {
      oracle_proof_hash: proofHash,
      oracle_signed_at: signResp.signed_at,
      oracle_audit_ref: signResp.audit_ref,
      onchain_tx_hash: relayResp.transactionHash,
      onchain_block_number: relayResp.blockNumber
    }, {
      timeout: 10000
    });
    
    // Log successful processing
    const processingTime = Date.now() - startTime;
    logger.info('Settlement callback processed successfully', {
      requestId,
      koreId,
      processingTime,
      auditRef: signResp.audit_ref,
      transactionHash: relayResp.transactionHash
    });
    
    await logAuditEvent('SETTLEMENT_PROCESSED', {
      requestId,
      koreId,
      uetr,
      settlement_ref,
      auditRef: signResp.audit_ref,
      transactionHash: relayResp.transactionHash,
      processingTime
    });
    
    return res.json({
      status: 'processed',
      koreId,
      auditRef: signResp.audit_ref,
      transactionHash: relayResp.transactionHash,
      processingTime,
      requestId
    });
    
  } catch (error) {
    const processingTime = Date.now() - startTime;
    
    logger.error('Settlement callback processing failed', {
      requestId,
      error: error.message,
      stack: error.stack,
      processingTime
    });
    
    await logAuditEvent('SETTLEMENT_PROCESSING_FAILED', {
      requestId,
      error: error.message,
      processingTime
    });
    
    return res.status(500).json({
      error: 'INTERNAL_ERROR',
      message: 'Settlement processing failed',
      requestId,
      processingTime
    });
  }
});

// Error handling middleware
app.use((error, req, res, next) => {
  logger.error('Unhandled error', {
    error: error.message,
    stack: error.stack,
    url: req.url,
    method: req.method
  });
  
  res.status(500).json({
    error: 'INTERNAL_ERROR',
    message: 'An unexpected error occurred'
  });
});

// 404 handler
app.use((req, res) => {
  res.status(404).json({
    error: 'NOT_FOUND',
    message: 'Endpoint not found'
  });
});

// Graceful shutdown
process.on('SIGTERM', () => {
  logger.info('SIGTERM received, shutting down gracefully');
  process.exit(0);
});

process.on('SIGINT', () => {
  logger.info('SIGINT received, shutting down gracefully');
  process.exit(0);
});

// Start server
app.listen(PORT, () => {
  logger.info('Oracle Relayer started', {
    port: PORT,
    version: '1.0.0',
    environment: process.env.NODE_ENV || 'development'
  });
});

module.exports = app;
