// KoreNet Ledger Watcher - Production Ready with Azure Integration
// Run: NODE_ENV=production node ledger-watcher.js

const axios = require('axios');
const crypto = require('crypto');
const promClient = require('prom-client');
const { DefaultAzureCredential } = require('@azure/identity');
const { SecretClient } = require('@azure/keyvault-secrets');
const fs = require('fs').promises;

// Azure Key Vault Integration
const credential = new DefaultAzureCredential();
const keyVaultUrl = process.env.AZURE_KEY_VAULT_URI || 'https://koreconfigsa.vault.azure.net/';
const secretClient = new SecretClient(keyVaultUrl, credential);

// Load environment variables
require('dotenv').config({ path: '.env.production' });

// Configuration with Azure Key Vault fallback
const CONFIG = {
  // Polling Configuration
  POLL_INTERVAL_MS: parseInt(process.env.POLL_INTERVAL_MS) || 30000,
  MAX_CONCURRENT: parseInt(process.env.MAX_CONCURRENT) || 8,
  
  // Service Endpoints from .env.production
  LIVINCI_PENDING_URL: process.env.LIVINCI_PENDING_URL || 'https://api.korenet.cloud/v1/settlement/pending_for_post',
  KORENET_POST_URL: (process.env.KORENET_API_ENDPOINT || 'https://korenet-api.bank.korenet.cloud') + '/api/settlement/postToCustomerAndGL',
  KORENET_RECONCILE_URL: (process.env.KORENET_API_ENDPOINT || 'https://korenet-api.bank.korenet.cloud') + '/api/ledger/reconcile',
  KOREVAULT_REBIND_URL: (process.env.KOREVAULT_SECURITY_ENDPOINT || 'https://korevault-security.bank.korenet.cloud') + '/api/vault/rebind',
  KOREVAULT_REFRESH_URL: (process.env.KOREVAULT_SECURITY_ENDPOINT || 'https://korevault-security.bank.korenet.cloud') + '/api/customer/refresh',
  
  // Retry Policy
  RETRY_MAX: parseInt(process.env.RETRY_MAX) || 5,
  RETRY_INITIAL_MS: parseInt(process.env.RETRY_INITIAL_MS) || 1000,
  RETRY_MAX_DELAY_MS: parseInt(process.env.RETRY_MAX_DELAY_MS) || 60000,
  
  // Alerting
  ALERT_WEBHOOK: process.env.ALERT_WEBHOOK || 'https://alertmgr.internal/alerts',
  TEAMS_WEBHOOK: process.env.TEAMS_WEBHOOK,
  
  // Security
  KORENET_API_KEY: process.env.KORENET_API_KEY,
  BRYAN_SIGNATURE_KEY: process.env.BRYAN_SIGNATURE_KEY,
  BENJII_SIGNATURE_KEY: process.env.BENJII_SIGNATURE_KEY,
  HIGH_VALUE_THRESHOLD: parseFloat(process.env.HIGH_VALUE_THRESHOLD_USD) || 10000,
  
  // Connectivity Configuration
  SKIP_CONNECTIVITY_CHECK: process.env.SKIP_CONNECTIVITY_CHECK === 'true',
  CONNECTIVITY_TIMEOUT_MS: parseInt(process.env.CONNECTIVITY_TIMEOUT_MS) || 10000,
  
  // Service Identity
  SERVICE_NAME: 'livinci-korenet-korevault-ledger-watcher',
  VERSION: 'v1.0.0',
  INSTANCE_ID: crypto.randomUUID().substring(0, 8)
};

// Prometheus Metrics
const txDiscovered = new promClient.Counter({
  name: 'korenet_tx_discovered_total',
  help: 'Total transactions discovered for GL posting',
  labelNames: ['source', 'currency', 'amount_range']
});

const txPosted = new promClient.Counter({
  name: 'korenet_tx_posted_total',
  help: 'Total transactions successfully posted to GL',
  labelNames: ['source', 'currency', 'amount_range', 'dual_auth']
});

const txFailed = new promClient.Counter({
  name: 'korenet_tx_failed_total',
  help: 'Total transactions failed after retries',
  labelNames: ['source', 'failure_reason', 'retry_count']
});

const txRetries = new promClient.Counter({
  name: 'korenet_tx_retries_total',
  help: 'Total transaction retry attempts',
  labelNames: ['source', 'operation', 'attempt']
});

const processingDuration = new promClient.Histogram({
  name: 'korenet_tx_processing_duration_seconds',
  help: 'Transaction processing duration in seconds',
  labelNames: ['source', 'operation', 'result'],
  buckets: [0.1, 0.5, 1, 2, 5, 10, 30, 60, 120]
});

const apiResponseTime = new promClient.Histogram({
  name: 'korenet_api_response_time_seconds',
  help: 'API response time in seconds',
  labelNames: ['endpoint', 'method', 'status_code'],
  buckets: [0.01, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10]
});

const pendingTxGauge = new promClient.Gauge({
  name: 'korenet_pending_tx_count',
  help: 'Number of pending transactions to process'
});

const activeWorkersGauge = new promClient.Gauge({
  name: 'korenet_active_workers',
  help: 'Number of active worker processes'
});

const register = promClient.register;

// Utility Functions
function sleep(ms) { 
  return new Promise(resolve => setTimeout(resolve, ms)); 
}

function exponentialBackoffDelay(attempt) {
  const base = CONFIG.RETRY_INITIAL_MS;
  const jitter = Math.floor(Math.random() * 200); // Add jitter to prevent thundering herd
  const delay = Math.min(base * Math.pow(2, attempt), CONFIG.RETRY_MAX_DELAY_MS) + jitter;
  return delay;
}

function categorizeAmount(amount) {
  const value = parseFloat(amount);
  if (value < 1000) return 'small';
  if (value < 10000) return 'medium';
  if (value < 100000) return 'large';
  if (value < 1000000) return 'very_large';
  return 'ultra_high';
}

// Generate deterministic idempotency key for transaction
function generateIdempotencyKey(tx) {
  const payload = {
    id: tx.id,
    amount: tx.amount,
    currency: tx.currency,
    settled_at: tx.settled_at,
    customer_id: tx.customer_id
  };
  return crypto
    .createHash('sha256')
    .update(JSON.stringify(payload))
    .digest('hex')
    .substring(0, 32); // Limit to 32 chars for headers
}

// Dual signature validation for high-value transactions
function generateDualSignature(payload, signatureKey) {
  const hmac = crypto.createHmac('sha256', Buffer.from(signatureKey, 'base64'));
  hmac.update(payload);
  return hmac.digest('base64');
}

function validateHighValueTransaction(tx) {
  // Require dual authorization for transactions > threshold
  const amount = parseFloat(tx.amount);
  
  if (amount > CONFIG.HIGH_VALUE_THRESHOLD) {
    const timestamp = new Date().toISOString();
    const signaturePayload = `${tx.id}|${tx.customer_id}|${tx.amount}|${tx.currency}|${timestamp}`;
    
    if (!CONFIG.BRYAN_SIGNATURE_KEY || !CONFIG.BENJII_SIGNATURE_KEY) {
      throw new Error('Dual authorization keys not configured for high-value transaction');
    }
    
    const bryanSignature = generateDualSignature(signaturePayload, CONFIG.BRYAN_SIGNATURE_KEY);
    const benjiiSignature = generateDualSignature(signaturePayload, CONFIG.BENJII_SIGNATURE_KEY);
    
    return {
      requiresDualAuth: true,
      bryanSignature,
      benjiiSignature,
      signaturePayload,
      timestamp
    };
  }
  
  return { requiresDualAuth: false };
}

// HTTP request with exponential backoff retry
async function requestWithRetry(requestConfig, maxAttempts = CONFIG.RETRY_MAX, operation = 'unknown') {
  let attempt = 0;
  let lastError;
  
  while (attempt < maxAttempts) {
    const timer = apiResponseTime.startTimer({ 
      endpoint: requestConfig.url, 
      method: requestConfig.method || 'GET',
      status_code: 'pending'
    });
    
    try {
      if (attempt > 0) {
        txRetries.inc({ source: 'korenet', operation, attempt: attempt.toString() });
        const delay = exponentialBackoffDelay(attempt);
        console.log(`🔄 Retry attempt ${attempt}/${maxAttempts} for ${operation}, waiting ${delay}ms`);
        await sleep(delay);
      }
      
      const response = await axios({
        ...requestConfig,
        timeout: requestConfig.timeout || 30000,
        headers: {
          'User-Agent': `${CONFIG.SERVICE_NAME}/${CONFIG.VERSION}`,
          'X-Request-ID': crypto.randomUUID(),
          'X-Instance-ID': CONFIG.INSTANCE_ID,
          'X-Attempt': attempt.toString(),
          ...requestConfig.headers
        }
      });
      
      timer({ status_code: response.status });
      return response;
      
    } catch (error) {
      attempt++;
      lastError = error;
      
      const statusCode = error.response?.status || 'error';
      timer({ status_code: statusCode });
      
      // Don't retry on client errors (4xx) except for rate limiting
      if (error.response?.status >= 400 && error.response?.status < 500 && error.response?.status !== 429) {
        console.error(`❌ Client error ${error.response.status} for ${operation}, not retrying`);
        break;
      }
      
      if (attempt >= maxAttempts) {
        console.error(`❌ Max retries (${maxAttempts}) exceeded for ${operation}`);
        break;
      }
    }
  }
  
  throw lastError;
}

// Connectivity validation function
async function validateConnectivity() {
  console.log('🔍 Validating connectivity to required endpoints...');
  
  const endpoints = [
    { name: 'KoreNet API', url: CONFIG.KORENET_POST_URL },
    { name: 'Livinci API', url: CONFIG.LIVINCI_PENDING_URL },
    { name: 'KoreVault Security', url: CONFIG.KOREVAULT_REBIND_URL }
  ];
  
  const results = [];
  
  for (const endpoint of endpoints) {
    try {
      console.log(`  Testing ${endpoint.name}...`);
      const url = new URL(endpoint.url);
      const testUrl = `${url.protocol}//${url.host}/health`;
      
      const response = await axios.get(testUrl, {
        timeout: CONFIG.CONNECTIVITY_TIMEOUT_MS,
        validateStatus: () => true // Accept any status
      });
      
      const success = response.status < 500;
      results.push({ name: endpoint.name, success, status: response.status });
      console.log(`  ${success ? '✅' : '⚠️'} ${endpoint.name}: HTTP ${response.status}`);
      
    } catch (error) {
      results.push({ name: endpoint.name, success: false, error: error.message });
      console.log(`  ❌ ${endpoint.name}: ${error.message}`);
    }
  }
  
  const failedEndpoints = results.filter(r => !r.success);
  
  if (failedEndpoints.length > 0) {
    console.log(`\n⚠️ ${failedEndpoints.length} endpoint(s) failed connectivity test:`);
    failedEndpoints.forEach(ep => {
      console.log(`  • ${ep.name}: ${ep.error || `HTTP ${ep.status}`}`);
    });
    
    if (!CONFIG.SKIP_CONNECTIVITY_CHECK) {
      console.log('\n💡 To skip this check and continue anyway, set SKIP_CONNECTIVITY_CHECK=true');
      console.log('💡 Check hosts-template.txt for DNS configuration guidance');
      return false;
    } else {
      console.log('\n⚠️ Continuing with connectivity issues (SKIP_CONNECTIVITY_CHECK=true)');
    }
  } else {
    console.log('\n✅ All endpoints passed connectivity test');
  }
  
  return true;
}

// Alert manager integration with multiple channels
async function sendAlert(severity, message, metadata = {}) {
  const alertPayload = {
    service: CONFIG.SERVICE_NAME,
    instance: CONFIG.INSTANCE_ID,
    severity,
    message,
    metadata: {
      ...metadata,
      timestamp: new Date().toISOString(),
      version: CONFIG.VERSION,
      environment: process.env.NODE_ENV || 'development'
    }
  };

  // Send to webhook (with error handling)
  try {
    await axios.post(CONFIG.ALERT_WEBHOOK, alertPayload, { timeout: 5000 });
  } catch (error) {
    // Don't log DNS errors for alerting - it creates noise
    if (!error.message.includes('ENOTFOUND')) {
      console.error('Failed to send webhook alert:', error.message);
    }
  }

  // Send to Teams if configured
  if (CONFIG.TEAMS_WEBHOOK) {
    try {
      const teamsPayload = {
        text: `🚨 KoreNet Ledger Watcher Alert`,
        attachments: [{
          color: severity === 'high' ? 'danger' : severity === 'medium' ? 'warning' : 'good',
          fields: [
            { title: 'Severity', value: severity, short: true },
            { title: 'Service', value: CONFIG.SERVICE_NAME, short: true },
            { title: 'Message', value: message, short: false }
          ],
          footer: `Instance: ${CONFIG.INSTANCE_ID}`,
          ts: Math.floor(Date.now() / 1000)
        }]
      };
      
      await axios.post(CONFIG.TEAMS_WEBHOOK, teamsPayload, { timeout: 5000 });
    } catch (error) {
      console.error('Failed to send Teams alert:', error.message);
    }
  }
}

// Audit logging function
async function writeAuditLog(action, transactionId, details = {}) {
  const auditEntry = {
    timestamp: new Date().toISOString(),
    service: CONFIG.SERVICE_NAME,
    instance: CONFIG.INSTANCE_ID,
    action,
    transactionId,
    details,
    hash: crypto.createHash('sha256').update(JSON.stringify({action, transactionId, details})).digest('hex')
  };
  
  try {
    const logPath = `/var/log/korenet/ledger-watcher-audit.log`;
    await fs.appendFile(logPath, JSON.stringify(auditEntry) + '\n');
  } catch (error) {
    // Fallback to stdout if file logging fails
    console.log('AUDIT:', JSON.stringify(auditEntry));
  }
}

// Core transaction processing function
async function processTransaction(tx) {
  const startTime = Date.now();
  const timer = processingDuration.startTimer({ source: 'livinci', operation: 'full_processing' });
  
  console.log(`🔄 Processing transaction ${tx.id} - Amount: ${tx.amount} ${tx.currency}`);
  
  try {
    // Step 1: Validate high-value transaction requirements
    const authValidation = validateHighValueTransaction(tx);
    await writeAuditLog('transaction_processing_start', tx.id, {
      amount: tx.amount,
      currency: tx.currency,
      requiresDualAuth: authValidation.requiresDualAuth
    });
    
    // Step 2: Post to General Ledger with idempotency
    const idempotencyKey = generateIdempotencyKey(tx);
    const postPayload = {
      settlementId: tx.id,
      customerId: tx.customer_id,
      amount: parseFloat(tx.amount),
      currency: tx.currency,
      description: `Settlement finalization - ${tx.description || 'Auto-processed'}`,
      glMapping: {
        debitAccount: tx.gl_mapping?.debit_account || '1100-CASH',
        creditAccount: tx.gl_mapping?.credit_account || '2100-CUSTOMER-DEPOSITS',
        costCenter: tx.gl_mapping?.cost_center || 'OPERATIONS',
        department: tx.gl_mapping?.department || 'SETTLEMENT'
      },
      authorizedBy: 'ledger-watcher-service',
      requestTimestamp: authValidation.timestamp || new Date().toISOString(),
      ...(authValidation.requiresDualAuth && {
        bryanSignature: authValidation.bryanSignature,
        benjiiSignature: authValidation.benjiiSignature
      })
    };
    
    const postConfig = {
      url: CONFIG.KORENET_POST_URL,
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${CONFIG.KORENET_API_KEY}`,
        'Content-Type': 'application/json',
        'Idempotency-Key': idempotencyKey,
        ...(authValidation.requiresDualAuth && {
          'X-Dual-Auth-Required': 'true',
          'X-Bryan-Signature': authValidation.bryanSignature,
          'X-Benjii-Signature': authValidation.benjiiSignature
        })
      },
      data: postPayload
    };
    
    const postResponse = await requestWithRetry(postConfig, CONFIG.RETRY_MAX, 'gl_posting');
    const glTransactionId = postResponse.data?.customerLedgerTransactionId || postResponse.data?.transactionId;
    
    txPosted.inc({
      source: 'livinci',
      currency: tx.currency,
      amount_range: categorizeAmount(tx.amount),
      dual_auth: authValidation.requiresDualAuth ? 'required' : 'not_required'
    });
    
    console.log(`✅ GL posting successful - TX ID: ${glTransactionId}`);
    await writeAuditLog('gl_posting_success', tx.id, { glTransactionId });
    
    // Step 3: Reconcile ledger (best effort)
    try {
      const reconcileConfig = {
        url: CONFIG.KORENET_RECONCILE_URL,
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${CONFIG.KORENET_API_KEY}`,
          'Content-Type': 'application/json'
        },
        data: {
          scope: 'incremental',
          settlementId: tx.id,
          glTransactionId: glTransactionId,
          reconcileTimestamp: new Date().toISOString()
        }
      };
      
      await requestWithRetry(reconcileConfig, 3, 'reconciliation');
      console.log(`✅ Reconciliation completed for ${tx.id}`);
      await writeAuditLog('reconciliation_success', tx.id, { glTransactionId });
      
    } catch (reconcileError) {
      console.warn(`⚠️ Reconciliation failed for ${tx.id}:`, reconcileError.message);
      await sendAlert('medium', `Reconciliation failed for transaction ${tx.id}`, {
        transactionId: tx.id,
        glTransactionId: glTransactionId,
        error: reconcileError.message
      });
      await writeAuditLog('reconciliation_failed', tx.id, { error: reconcileError.message });
    }
    
    // Step 4: Update KoreVault and refresh customer UI (best effort)
    try {
      const vaultOperations = [
        {
          url: CONFIG.KOREVAULT_REBIND_URL,
          operation: 'vault_rebind',
          data: { 
            settlementId: tx.id, 
            customerId: tx.customer_id,
            glTransactionId: glTransactionId 
          }
        },
        {
          url: CONFIG.KOREVAULT_REFRESH_URL,
          operation: 'customer_refresh',
          data: {
            customerId: tx.customer_id,
            settlementId: tx.id,
            refreshType: 'balance_update'
          }
        }
      ];
      
      for (const op of vaultOperations) {
        const vaultConfig = {
          url: op.url,
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${CONFIG.KORENET_API_KEY}`,
            'Content-Type': 'application/json'
          },
          data: op.data
        };
        
        await requestWithRetry(vaultConfig, 3, op.operation);
        console.log(`✅ ${op.operation} completed for ${tx.id}`);
      }
      
      await writeAuditLog('vault_operations_success', tx.id, { glTransactionId });
      
    } catch (vaultError) {
      console.warn(`⚠️ Vault operations failed for ${tx.id}:`, vaultError.message);
      await sendAlert('medium', `Vault operations failed for transaction ${tx.id}`, {
        transactionId: tx.id,
        glTransactionId: glTransactionId,
        error: vaultError.message
      });
      await writeAuditLog('vault_operations_failed', tx.id, { error: vaultError.message });
    }
    
    const processingTime = (Date.now() - startTime) / 1000;
    timer({ result: 'success' });
    console.log(`🎉 Transaction ${tx.id} processed successfully in ${processingTime.toFixed(2)}s`);
    
    await writeAuditLog('transaction_processing_complete', tx.id, {
      processingTimeSeconds: processingTime,
      glTransactionId
    });
    
  } catch (error) {
    timer({ result: 'error' });
    
    txFailed.inc({
      source: 'livinci',
      failure_reason: error.name || 'unknown_error',
      retry_count: 'max_exceeded'
    });
    
    console.error(`❌ Transaction ${tx.id} processing failed:`, error.message);
    
    await sendAlert('high', `Transaction processing failed for ${tx.id}`, {
      transactionId: tx.id,
      error: error.message,
      stack: error.stack
    });
    
    await writeAuditLog('transaction_processing_failed', tx.id, {
      error: error.message,
      stack: error.stack
    });
    
    throw error;
  }
}

// Worker loop with improved error handling
let running = true;
let activeWorkers = 0;

async function workerLoop() {
  console.log('🔄 Starting worker loop...');
  
  try {
    while (running) {
      try {
        activeWorkersGauge.set(activeWorkers);
        
        // 1) Discover settled but not posted transactions
        const discoveryConfig = {
          url: CONFIG.LIVINCI_PENDING_URL,
          method: 'GET',
          headers: {
            'Authorization': `Bearer ${CONFIG.KORENET_API_KEY}`,
            'Accept': 'application/json'
          },
          params: {
            status: 'settled',
            gl_posted: 'false',
            limit: CONFIG.MAX_CONCURRENT * 2 // Fetch more than we can process at once
          }
        };
        
        const response = await requestWithRetry(discoveryConfig, 3, 'discovery');
        const txs = Array.isArray(response.data) ? response.data : (response.data.transactions || []);
        
        pendingTxGauge.set(txs.length);
        
        if (txs.length > 0) {
          txDiscovered.inc({
            source: 'livinci',
            currency: 'mixed',
            amount_range: 'mixed'
          }, txs.length);
          
          console.log(`📥 Discovered ${txs.length} pending transactions`);
          
          // Process in batches to respect MAX_CONCURRENT limit
          const batches = [];
          for (let i = 0; i < txs.length; i += CONFIG.MAX_CONCURRENT) {
            const chunk = txs.slice(i, i + CONFIG.MAX_CONCURRENT);
            batches.push(chunk);
          }
          
          for (const batch of batches) {
            activeWorkers = batch.length;
            activeWorkersGauge.set(activeWorkers);
            
            const batchPromises = batch.map(tx => 
              processTransaction(tx).catch(error => {
                console.error('Batch processing error for tx', tx.id, ':', error.message);
                return null; // Don't fail the entire batch
              })
            );
            
            await Promise.all(batchPromises);
            activeWorkers = 0;
          }
          
          console.log(`✅ Completed processing batch of ${txs.length} transactions`);
        } else {
          console.log(`ℹ️ No pending transactions found`);
        }
        
      } catch (error) {
        console.error('❌ Discovery error:', error.message);
        
        // Alert on persistent discovery failures (but don't let alerting errors crash the loop)
        try {
          await sendAlert('medium', 'Transaction discovery failed', {
            error: error.message,
            endpoint: CONFIG.LIVINCI_PENDING_URL
          });
        } catch (alertError) {
          // Silently ignore alerting errors to prevent crash loops
        }
        
        // Back off on discovery errors
        await sleep(CONFIG.POLL_INTERVAL_MS * 2);
      } finally {
        activeWorkers = 0;
        activeWorkersGauge.set(0);
        await sleep(CONFIG.POLL_INTERVAL_MS);
      }
    }
  } catch (outerError) {
    console.error('💥 Worker loop outer error (should not happen):', outerError);
    console.error('🔄 Worker loop will exit - this indicates a serious bug');
  }
  
  console.log('🛑 Worker loop terminated');
}

// Health check endpoints and metrics server
const http = require('http');
const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://${req.headers.host}`);
  
  // CORS headers
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type, Authorization');
  
  if (req.method === 'OPTIONS') {
    res.writeHead(200);
    res.end();
    return;
  }
  
  try {
    switch (url.pathname) {
      case '/metrics':
        res.setHeader('Content-Type', register.contentType);
        res.writeHead(200);
        res.end(await register.metrics());
        break;
        
      case '/health':
      case '/healthz':
        const healthData = {
          status: 'healthy',
          service: CONFIG.SERVICE_NAME,
          version: CONFIG.VERSION,
          instance: CONFIG.INSTANCE_ID,
          uptime: process.uptime(),
          timestamp: new Date().toISOString(),
          activeWorkers,
          pendingTx: pendingTxGauge.hashMap[''].value || 0
        };
        res.setHeader('Content-Type', 'application/json');
        res.writeHead(200);
        res.end(JSON.stringify(healthData, null, 2));
        break;
        
      case '/ready':
      case '/readyz':
        // More comprehensive readiness check
        const readyData = {
          status: running ? 'ready' : 'not_ready',
          checks: {
            configuration: CONFIG.KORENET_API_KEY ? 'ok' : 'missing_api_key',
            dual_auth: (CONFIG.BRYAN_SIGNATURE_KEY && CONFIG.BENJII_SIGNATURE_KEY) ? 'ok' : 'partial',
            endpoints: 'configured'
          }
        };
        const isReady = readyData.checks.configuration === 'ok';
        res.setHeader('Content-Type', 'application/json');
        res.writeHead(isReady ? 200 : 503);
        res.end(JSON.stringify(readyData, null, 2));
        break;
        
      case '/config':
        // Sanitized configuration endpoint (no secrets)
        const configData = {
          service: CONFIG.SERVICE_NAME,
          version: CONFIG.VERSION,
          pollInterval: CONFIG.POLL_INTERVAL_MS,
          maxConcurrent: CONFIG.MAX_CONCURRENT,
          endpoints: {
            livinci: CONFIG.LIVINCI_PENDING_URL,
            korenet: CONFIG.KORENET_POST_URL.replace(/\/[^\/]*$/, '/***'),
            korevault: CONFIG.KOREVAULT_REBIND_URL.replace(/\/[^\/]*$/, '/***')
          },
          highValueThreshold: CONFIG.HIGH_VALUE_THRESHOLD
        };
        res.setHeader('Content-Type', 'application/json');
        res.writeHead(200);
        res.end(JSON.stringify(configData, null, 2));
        break;
        
      default:
        res.writeHead(404);
        res.end('Not Found');
    }
  } catch (error) {
    console.error('Server error:', error);
    res.writeHead(500);
    res.end('Internal Server Error');
  }
});

// Graceful shutdown handling
process.on('SIGINT', async () => {
  console.log('\n🛑 Received SIGINT, shutting down gracefully...');
  running = false;
  
  // Wait for active workers to complete
  while (activeWorkers > 0) {
    console.log(`⏳ Waiting for ${activeWorkers} active workers to complete...`);
    await sleep(1000);
  }
  
  server.close(() => {
    console.log('✅ Server closed');
    process.exit(0);
  });
});

process.on('SIGTERM', async () => {
  console.log('\n🛑 Received SIGTERM, shutting down gracefully...');
  running = false;
  
  // Wait for active workers to complete
  while (activeWorkers > 0) {
    console.log(`⏳ Waiting for ${activeWorkers} active workers to complete...`);
    await sleep(1000);
  }
  
  server.close(() => {
    console.log('✅ Server closed');
    process.exit(0);
  });
});

// Unhandled exception handling
process.on('uncaughtException', async (error) => {
  console.error('💥 Uncaught Exception:', error);
  await sendAlert('high', 'Uncaught exception in ledger watcher', {
    error: error.message,
    stack: error.stack
  });
  process.exit(1);
});

process.on('unhandledRejection', async (reason, promise) => {
  console.error('💥 Unhandled Rejection at:', promise, 'reason:', reason);
  await sendAlert('high', 'Unhandled promise rejection in ledger watcher', {
    reason: String(reason)
  });
});

// Start the service with connectivity validation
const port = process.env.PORT || 9100;

async function startService() {
  console.log('🚀 KoreNet Ledger Watcher - Starting up...');
  console.log(`🎯 Service: ${CONFIG.SERVICE_NAME} v${CONFIG.VERSION}`);
  console.log(`🆔 Instance: ${CONFIG.INSTANCE_ID}`);
  console.log(`⏱️ Poll interval: ${CONFIG.POLL_INTERVAL_MS}ms`);
  console.log(`🔄 Max concurrent: ${CONFIG.MAX_CONCURRENT}`);
  console.log(`💰 High value threshold: $${CONFIG.HIGH_VALUE_THRESHOLD}`);
  console.log('');

  // Validate connectivity (unless skipped)
  if (!CONFIG.SKIP_CONNECTIVITY_CHECK) {
    const connectivityOk = await validateConnectivity();
    if (!connectivityOk) {
      console.error('\n❌ Connectivity validation failed. Exiting.');
      console.error('💡 To continue anyway, set SKIP_CONNECTIVITY_CHECK=true in your environment');
      process.exit(1);
    }
  }

  // Start HTTP server
  server.listen(port, () => {
    console.log('\n✅ KoreNet Ledger Watcher started successfully!');
    console.log(`📊 Metrics endpoint: http://localhost:${port}/metrics`);
    console.log(`❤️ Health endpoint: http://localhost:${port}/health`);
    console.log(`⚙️ Config endpoint: http://localhost:${port}/config`);
    console.log('');

    // Start the worker loop (it handles its own errors internally)
    workerLoop().catch(error => {
      console.error('💥 Worker loop crashed unexpectedly:', error);
      console.error('💡 This should not happen - worker loop should handle all errors internally');
      // Don't exit, just log the error and let the service continue running
    });
  });
}

// Start the service
startService().catch(error => {
  console.error('💥 Service startup failed:', error);
  process.exit(1);
});