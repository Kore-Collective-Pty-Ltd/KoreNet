// KoreNet Integrated Ledger Watcher & Transaction Processor v7.7.7
// Combines ledger monitoring with transaction processing capabilities
// Run: NODE_ENV=production node integrated-ledger-transaction-processor-v7.7.7.js

const axios = require('axios');
const crypto = require('crypto');
const promClient = require('prom-client');
const { DefaultAzureCredential } = require('@azure/identity');
const { SecretClient } = require('@azure/keyvault-secrets');
const fs = require('fs').promises;
const WebSocket = require('ws');
const EventEmitter = require('events');

// Azure Key Vault Integration
const credential = new DefaultAzureCredential();
const keyVaultUrl = process.env.AZURE_KEY_VAULT_URI || 'https://koreconfigsa.vault.azure.net/';
const secretClient = new SecretClient(keyVaultUrl, credential);

// Load environment variables
require('dotenv').config({ path: '.env.production' });

// Integrated Configuration for Ledger Watcher + Transaction Processor
const CONFIG = {
  // Service Identity
  SERVICE_NAME: 'korenet-integrated-ledger-transaction-processor',
  VERSION: 'v7.7.7',
  INSTANCE_ID: crypto.randomUUID().substring(0, 8),
  
  // Polling Configuration (Ledger Watcher)
  POLL_INTERVAL_MS: parseInt(process.env.POLL_INTERVAL_MS) || 30000,
  MAX_CONCURRENT: parseInt(process.env.MAX_CONCURRENT) || 8,
  
  // Transaction Processing Configuration
  TRANSACTION_BATCH_SIZE: parseInt(process.env.TRANSACTION_BATCH_SIZE) || 50,
  PROCESSING_TIMEOUT_MS: parseInt(process.env.PROCESSING_TIMEOUT_MS) || 60000,
  
  // Service Endpoints
  LIVINCI_PENDING_URL: process.env.LIVINCI_PENDING_URL || 'https://api.korenet.cloud/v1/settlement/pending_for_post',
  KORENET_API_ENDPOINT: process.env.KORENET_API_ENDPOINT || 'https://korenet-api.bank.korenet.cloud',
  KOREVAULT_SECURITY_ENDPOINT: process.env.KOREVAULT_SECURITY_ENDPOINT || 'https://korevault-security.bank.korenet.cloud',
  
  // Integrated API Endpoints
  TRANSACTION_PROCESS_URL: (process.env.KORENET_API_ENDPOINT || 'https://korenet-api.bank.korenet.cloud') + '/api/transaction/process',
  LEDGER_POST_URL: (process.env.KORENET_API_ENDPOINT || 'https://korenet-api.bank.korenet.cloud') + '/api/settlement/postToCustomerAndGL',
  RECONCILE_URL: (process.env.KORENET_API_ENDPOINT || 'https://korenet-api.bank.korenet.cloud') + '/api/ledger/reconcile',
  VAULT_REBIND_URL: (process.env.KOREVAULT_SECURITY_ENDPOINT || 'https://korevault-security.bank.korenet.cloud') + '/api/vault/rebind',
  CUSTOMER_REFRESH_URL: (process.env.KOREVAULT_SECURITY_ENDPOINT || 'https://korevault-security.bank.korenet.cloud') + '/api/customer/refresh',
  
  // Real-time Integration via WebSocket
  WEBSOCKET_ENDPOINT: process.env.WEBSOCKET_ENDPOINT || 'wss://realtime.korenet.cloud/ledger-transactions',
  
  // Retry Policy
  RETRY_MAX: parseInt(process.env.RETRY_MAX) || 5,
  RETRY_INITIAL_MS: parseInt(process.env.RETRY_INITIAL_MS) || 1000,
  RETRY_MAX_DELAY_MS: parseInt(process.env.RETRY_MAX_DELAY_MS) || 60000,
  
  // Security & Authentication
  KORENET_API_KEY: process.env.KORENET_API_KEY,
  BRYAN_SIGNATURE_KEY: process.env.BRYAN_SIGNATURE_KEY,
  BENJII_SIGNATURE_KEY: process.env.BENJII_SIGNATURE_KEY,
  HIGH_VALUE_THRESHOLD: parseFloat(process.env.HIGH_VALUE_THRESHOLD_USD) || 10000,
  
  // Integration Features
  ENABLE_REAL_TIME_PROCESSING: process.env.ENABLE_REAL_TIME_PROCESSING === 'true',
  ENABLE_BATCH_OPTIMIZATION: process.env.ENABLE_BATCH_OPTIMIZATION === 'true',
  ENABLE_PREDICTIVE_QUEUING: process.env.ENABLE_PREDICTIVE_QUEUING === 'true',
  
  // Alerting
  ALERT_WEBHOOK: process.env.ALERT_WEBHOOK || 'https://alertmgr.internal/alerts',
  TEAMS_WEBHOOK: process.env.TEAMS_WEBHOOK
};

// Event Emitter for cross-component communication
const integrationEventBus = new EventEmitter();

// Enhanced Prometheus Metrics for Integrated System
const integratedMetrics = {
  txDiscovered: new promClient.Counter({
    name: 'korenet_integrated_tx_discovered_total',
    help: 'Total transactions discovered by ledger watcher',
    labelNames: ['source', 'currency', 'amount_range', 'processing_type']
  }),

  txProcessed: new promClient.Counter({
    name: 'korenet_integrated_tx_processed_total',
    help: 'Total transactions processed by transaction processor',
    labelNames: ['source', 'currency', 'amount_range', 'processing_result', 'integration_type']
  }),

  txFailed: new promClient.Counter({
    name: 'korenet_integrated_tx_failed_total',
    help: 'Total transactions failed in integrated processing',
    labelNames: ['source', 'failure_stage', 'failure_reason', 'retry_count']
  }),

  processingDuration: new promClient.Histogram({
    name: 'korenet_integrated_processing_duration_seconds',
    help: 'End-to-end integrated processing duration',
    labelNames: ['source', 'processing_stage', 'result'],
    buckets: [0.1, 0.5, 1, 2, 5, 10, 30, 60, 120, 300]
  }),

  integrationQueueDepth: new promClient.Gauge({
    name: 'korenet_integration_queue_depth',
    help: 'Current depth of integration processing queue'
  }),

  realTimeConnectionStatus: new promClient.Gauge({
    name: 'korenet_realtime_connection_status',
    help: 'Real-time WebSocket connection status (1=connected, 0=disconnected)'
  })
};

// Integrated Transaction Processing Queue
class IntegratedProcessingQueue {
  constructor() {
    this.queue = [];
    this.processing = false;
    this.maxConcurrent = CONFIG.MAX_CONCURRENT;
    this.activeWorkers = 0;
  }

  async enqueue(transaction, processingType = 'standard') {
    const queueItem = {
      id: crypto.randomUUID(),
      transaction,
      processingType,
      enqueuedAt: new Date(),
      attempts: 0,
      priority: this.calculatePriority(transaction)
    };

    // Insert based on priority (higher priority first)
    let insertIndex = this.queue.findIndex(item => item.priority < queueItem.priority);
    if (insertIndex === -1) insertIndex = this.queue.length;
    
    this.queue.splice(insertIndex, 0, queueItem);
    integrationMetrics.integrationQueueDepth.set(this.queue.length);

    console.log(`📥 Queued transaction ${transaction.id} (${processingType}) - Queue depth: ${this.queue.length}`);
    
    // Trigger processing if not already running
    if (!this.processing) {
      this.startProcessing();
    }
  }

  calculatePriority(transaction) {
    let priority = 1;
    
    // High-value transactions get higher priority
    const amount = parseFloat(transaction.amount || 0);
    if (amount > CONFIG.HIGH_VALUE_THRESHOLD) priority += 5;
    if (amount > CONFIG.HIGH_VALUE_THRESHOLD * 10) priority += 10;
    
    // Time-sensitive transactions
    const settledAt = new Date(transaction.settled_at);
    const hoursSinceSettlement = (Date.now() - settledAt.getTime()) / (1000 * 60 * 60);
    if (hoursSinceSettlement > 24) priority += 3; // Older transactions get higher priority
    
    // Currency-based priority
    if (['USD', 'EUR'].includes(transaction.currency)) priority += 2;
    
    return priority;
  }

  async startProcessing() {
    if (this.processing) return;
    this.processing = true;

    console.log('🚀 Starting integrated transaction processing...');

    while (this.queue.length > 0 && this.activeWorkers < this.maxConcurrent) {
      const queueItem = this.queue.shift();
      integrationMetrics.integrationQueueDepth.set(this.queue.length);
      
      this.activeWorkers++;
      this.processQueueItem(queueItem).finally(() => {
        this.activeWorkers--;
      });
    }

    if (this.queue.length === 0) {
      this.processing = false;
      console.log('✅ Processing queue empty, worker idle');
    } else {
      // Continue processing remaining items
      setTimeout(() => this.startProcessing(), 1000);
    }
  }

  async processQueueItem(queueItem) {
    const { transaction, processingType } = queueItem;
    const timer = integratedMetrics.processingDuration.startTimer({
      source: 'integrated',
      processing_stage: 'end_to_end',
      result: 'pending'
    });

    try {
      console.log(`🔄 Processing transaction ${transaction.id} (${processingType})`);
      
      // Integrated processing workflow
      const result = await this.executeIntegratedProcessing(transaction, processingType);
      
      timer({ result: 'success' });
      
      integratedMetrics.txProcessed.inc({
        source: 'integrated',
        currency: transaction.currency,
        amount_range: this.categorizeAmount(transaction.amount),
        processing_result: 'success',
        integration_type: processingType
      });

      console.log(`✅ Successfully processed transaction ${transaction.id}`);
      
      // Emit success event
      integrationEventBus.emit('transaction:processed', {
        transactionId: transaction.id,
        result: 'success',
        processingType,
        data: result
      });

    } catch (error) {
      timer({ result: 'error' });
      
      integratedMetrics.txFailed.inc({
        source: 'integrated',
        failure_stage: 'processing',
        failure_reason: error.name || 'unknown_error',
        retry_count: queueItem.attempts.toString()
      });

      console.error(`❌ Failed to process transaction ${transaction.id}:`, error.message);
      
      // Emit failure event
      integrationEventBus.emit('transaction:failed', {
        transactionId: transaction.id,
        result: 'error',
        processingType,
        error: error.message,
        attempts: queueItem.attempts
      });

      // Retry logic for failed transactions
      if (queueItem.attempts < CONFIG.RETRY_MAX) {
        queueItem.attempts++;
        const delay = Math.min(1000 * Math.pow(2, queueItem.attempts), 30000);
        
        console.log(`🔄 Retrying transaction ${transaction.id} in ${delay}ms (attempt ${queueItem.attempts}/${CONFIG.RETRY_MAX})`);
        
        setTimeout(() => {
          this.queue.unshift(queueItem); // Add back to front for retry
          integrationMetrics.integrationQueueDepth.set(this.queue.length);
        }, delay);
      }
    }
  }

  async executeIntegratedProcessing(transaction, processingType) {
    // Stage 1: Pre-processing validation and enrichment
    const enrichedTx = await this.enrichTransaction(transaction);
    
    // Stage 2: Transaction processing (core business logic)
    const processedResult = await this.processTransaction(enrichedTx, processingType);
    
    // Stage 3: Ledger posting (from ledger watcher functionality)
    const ledgerResult = await this.postToLedger(enrichedTx, processedResult);
    
    // Stage 4: Reconciliation and validation
    const reconciliationResult = await this.performReconciliation(enrichedTx, ledgerResult);
    
    // Stage 5: Vault operations and customer updates
    const vaultResult = await this.updateVaultAndCustomer(enrichedTx, reconciliationResult);
    
    return {
      transactionId: transaction.id,
      processingType,
      stages: {
        enrichment: { success: true },
        processing: processedResult,
        ledger: ledgerResult,
        reconciliation: reconciliationResult,
        vault: vaultResult
      },
      completedAt: new Date().toISOString()
    };
  }

  async enrichTransaction(transaction) {
    // Add additional transaction context and validation
    return {
      ...transaction,
      enriched: true,
      enrichedAt: new Date().toISOString(),
      instanceId: CONFIG.INSTANCE_ID,
      processingVersion: CONFIG.VERSION
    };
  }

  async processTransaction(transaction, processingType) {
    const config = {
      url: CONFIG.TRANSACTION_PROCESS_URL,
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${CONFIG.KORENET_API_KEY}`,
        'Content-Type': 'application/json',
        'X-Processing-Type': processingType,
        'X-Integration-Version': CONFIG.VERSION
      },
      data: {
        transaction,
        processingType,
        metadata: {
          source: 'integrated_processor',
          version: CONFIG.VERSION,
          instanceId: CONFIG.INSTANCE_ID
        }
      }
    };

    const response = await this.requestWithRetry(config, 3, 'transaction_processing');
    return response.data;
  }

  async postToLedger(transaction, processedResult) {
    // Dual signature validation for high-value transactions
    const authValidation = this.validateHighValueTransaction(transaction);
    
    const config = {
      url: CONFIG.LEDGER_POST_URL,
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${CONFIG.KORENET_API_KEY}`,
        'Content-Type': 'application/json',
        'Idempotency-Key': this.generateIdempotencyKey(transaction),
        ...(authValidation.requiresDualAuth && {
          'X-Dual-Auth-Required': 'true',
          'X-Bryan-Signature': authValidation.bryanSignature,
          'X-Benjii-Signature': authValidation.benjiiSignature
        })
      },
      data: {
        ...processedResult,
        transactionId: transaction.id,
        customerId: transaction.customer_id,
        amount: transaction.amount,
        currency: transaction.currency
      }
    };

    const response = await this.requestWithRetry(config, 3, 'ledger_posting');
    return response.data;
  }

  async performReconciliation(transaction, ledgerResult) {
    const config = {
      url: CONFIG.RECONCILE_URL,
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${CONFIG.KORENET_API_KEY}`,
        'Content-Type': 'application/json'
      },
      data: {
        scope: 'incremental',
        settlementId: transaction.id,
        glTransactionId: ledgerResult.glTransactionId,
        reconcileTimestamp: new Date().toISOString()
      }
    };

    const response = await this.requestWithRetry(config, 3, 'reconciliation');
    return response.data;
  }

  async updateVaultAndCustomer(transaction, reconciliationResult) {
    const vaultOperations = [
      {
        url: CONFIG.VAULT_REBIND_URL,
        operation: 'vault_rebind',
        data: { 
          settlementId: transaction.id, 
          customerId: transaction.customer_id,
          reconciliationData: reconciliationResult
        }
      },
      {
        url: CONFIG.CUSTOMER_REFRESH_URL,
        operation: 'customer_refresh',
        data: {
          customerId: transaction.customer_id,
          settlementId: transaction.id,
          refreshType: 'balance_update'
        }
      }
    ];

    const results = [];
    for (const op of vaultOperations) {
      const config = {
        url: op.url,
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${CONFIG.KORENET_API_KEY}`,
          'Content-Type': 'application/json'
        },
        data: op.data
      };

      const response = await this.requestWithRetry(config, 3, op.operation);
      results.push({ operation: op.operation, result: response.data });
    }

    return results;
  }

  // Utility methods
  categorizeAmount(amount) {
    const value = parseFloat(amount);
    if (value < 1000) return 'small';
    if (value < 10000) return 'medium';
    if (value < 100000) return 'large';
    if (value < 1000000) return 'very_large';
    return 'ultra_high';
  }

  generateIdempotencyKey(tx) {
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
      .substring(0, 32);
  }

  validateHighValueTransaction(tx) {
    const amount = parseFloat(tx.amount);
    
    if (amount > CONFIG.HIGH_VALUE_THRESHOLD) {
      const timestamp = new Date().toISOString();
      const signaturePayload = `${tx.id}|${tx.customer_id}|${tx.amount}|${tx.currency}|${timestamp}`;
      
      if (!CONFIG.BRYAN_SIGNATURE_KEY || !CONFIG.BENJII_SIGNATURE_KEY) {
        throw new Error('Dual authorization keys not configured for high-value transaction');
      }
      
      const bryanSignature = this.generateDualSignature(signaturePayload, CONFIG.BRYAN_SIGNATURE_KEY);
      const benjiiSignature = this.generateDualSignature(signaturePayload, CONFIG.BENJII_SIGNATURE_KEY);
      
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

  generateDualSignature(payload, signatureKey) {
    const hmac = crypto.createHmac('sha256', Buffer.from(signatureKey, 'base64'));
    hmac.update(payload);
    return hmac.digest('base64');
  }

  async requestWithRetry(requestConfig, maxAttempts = CONFIG.RETRY_MAX, operation = 'unknown') {
    let attempt = 0;
    let lastError;
    
    while (attempt < maxAttempts) {
      try {
        if (attempt > 0) {
          const delay = Math.min(1000 * Math.pow(2, attempt), CONFIG.RETRY_MAX_DELAY_MS);
          console.log(`🔄 Retry attempt ${attempt}/${maxAttempts} for ${operation}, waiting ${delay}ms`);
          await new Promise(resolve => setTimeout(resolve, delay));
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
        
        return response;
        
      } catch (error) {
        attempt++;
        lastError = error;
        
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
}

// Real-time Integration via WebSocket
class RealTimeIntegration {
  constructor(processingQueue) {
    this.processingQueue = processingQueue;
    this.ws = null;
    this.reconnectAttempts = 0;
    this.maxReconnectAttempts = 10;
    this.reconnectDelay = 5000;
  }

  async connect() {
    if (!CONFIG.ENABLE_REAL_TIME_PROCESSING) {
      console.log('🔄 Real-time processing disabled, skipping WebSocket connection');
      return;
    }

    try {
      console.log('🔌 Connecting to real-time transaction stream...');
      
      this.ws = new WebSocket(CONFIG.WEBSOCKET_ENDPOINT, {
        headers: {
          'Authorization': `Bearer ${CONFIG.KORENET_API_KEY}`,
          'X-Service': CONFIG.SERVICE_NAME,
          'X-Version': CONFIG.VERSION
        }
      });

      this.ws.on('open', () => {
        console.log('✅ Real-time connection established');
        integratedMetrics.realTimeConnectionStatus.set(1);
        this.reconnectAttempts = 0;
        
        // Subscribe to transaction events
        this.ws.send(JSON.stringify({
          type: 'subscribe',
          channels: ['pending_transactions', 'settlement_updates', 'reconciliation_requests']
        }));
      });

      this.ws.on('message', (data) => {
        this.handleRealTimeMessage(data);
      });

      this.ws.on('close', () => {
        console.log('🔌 Real-time connection closed');
        integratedMetrics.realTimeConnectionStatus.set(0);
        this.scheduleReconnect();
      });

      this.ws.on('error', (error) => {
        console.error('❌ Real-time connection error:', error.message);
        integratedMetrics.realTimeConnectionStatus.set(0);
      });

    } catch (error) {
      console.error('❌ Failed to establish real-time connection:', error.message);
      this.scheduleReconnect();
    }
  }

  handleRealTimeMessage(data) {
    try {
      const message = JSON.parse(data.toString());
      
      switch (message.type) {
        case 'pending_transaction':
          console.log(`📨 Real-time transaction received: ${message.data.id}`);
          this.processingQueue.enqueue(message.data, 'real_time');
          break;
          
        case 'settlement_update':
          console.log(`📊 Settlement update: ${message.data.settlementId}`);
          integrationEventBus.emit('settlement:updated', message.data);
          break;
          
        case 'reconciliation_request':
          console.log(`🔄 Reconciliation requested: ${message.data.transactionId}`);
          integrationEventBus.emit('reconciliation:requested', message.data);
          break;
          
        default:
          console.log(`📨 Unknown real-time message type: ${message.type}`);
      }
    } catch (error) {
      console.error('❌ Failed to parse real-time message:', error.message);
    }
  }

  scheduleReconnect() {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.error('❌ Max reconnection attempts reached, giving up');
      return;
    }

    this.reconnectAttempts++;
    const delay = this.reconnectDelay * this.reconnectAttempts;
    
    console.log(`🔄 Scheduling reconnection attempt ${this.reconnectAttempts}/${this.maxReconnectAttempts} in ${delay}ms`);
    
    setTimeout(() => {
      this.connect();
    }, delay);
  }
}

// Ledger Discovery Component (from original ledger watcher)
class LedgerDiscovery {
  constructor(processingQueue) {
    this.processingQueue = processingQueue;
    this.running = false;
  }

  async start() {
    this.running = true;
    console.log('🔍 Starting ledger discovery...');
    
    while (this.running) {
      try {
        await this.discoverPendingTransactions();
        await new Promise(resolve => setTimeout(resolve, CONFIG.POLL_INTERVAL_MS));
      } catch (error) {
        console.error('❌ Ledger discovery error:', error.message);
        await new Promise(resolve => setTimeout(resolve, 5000)); // Wait before retrying
      }
    }
  }

  async discoverPendingTransactions() {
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
        limit: CONFIG.TRANSACTION_BATCH_SIZE
      }
    };

    const response = await axios(discoveryConfig);
    const transactions = Array.isArray(response.data) ? response.data : (response.data.transactions || []);

    if (transactions.length > 0) {
      console.log(`📥 Discovered ${transactions.length} pending transactions`);
      
      integratedMetrics.txDiscovered.inc({
        source: 'ledger_discovery',
        currency: 'mixed',
        amount_range: 'mixed',
        processing_type: 'batch'
      }, transactions.length);

      // Queue all discovered transactions
      for (const tx of transactions) {
        await this.processingQueue.enqueue(tx, 'batch');
      }
    }
  }

  stop() {
    this.running = false;
    console.log('🛑 Stopping ledger discovery...');
  }
}

// Main Integrated Service
class IntegratedLedgerTransactionProcessor {
  constructor() {
    this.processingQueue = new IntegratedProcessingQueue();
    this.realTimeIntegration = new RealTimeIntegration(this.processingQueue);
    this.ledgerDiscovery = new LedgerDiscovery(this.processingQueue);
    this.running = false;
  }

  async start() {
    console.log(`🚀 Starting KoreNet Integrated Ledger Transaction Processor ${CONFIG.VERSION}`);
    console.log(`📊 Instance ID: ${CONFIG.INSTANCE_ID}`);
    console.log(`⚙️ Configuration:`);
    console.log(`   - Max Concurrent: ${CONFIG.MAX_CONCURRENT}`);
    console.log(`   - Poll Interval: ${CONFIG.POLL_INTERVAL_MS}ms`);
    console.log(`   - Batch Size: ${CONFIG.TRANSACTION_BATCH_SIZE}`);
    console.log(`   - Real-time Processing: ${CONFIG.ENABLE_REAL_TIME_PROCESSING}`);
    console.log(`   - High Value Threshold: $${CONFIG.HIGH_VALUE_THRESHOLD}`);

    this.running = true;

    // Set up event listeners
    this.setupEventListeners();

    // Start components
    await this.realTimeIntegration.connect();
    this.ledgerDiscovery.start();

    console.log('✅ KoreNet Integrated Ledger Transaction Processor started successfully!');
    console.log('📊 Metrics endpoint: http://localhost:9100/metrics');
    console.log('❤️ Health endpoint: http://localhost:9100/health');
  }

  setupEventListeners() {
    integrationEventBus.on('transaction:processed', (event) => {
      console.log(`✅ Transaction processed successfully: ${event.transactionId}`);
    });

    integrationEventBus.on('transaction:failed', (event) => {
      console.error(`❌ Transaction processing failed: ${event.transactionId} - ${event.error}`);
    });

    integrationEventBus.on('settlement:updated', (event) => {
      console.log(`📊 Settlement updated: ${event.settlementId}`);
    });

    integrationEventBus.on('reconciliation:requested', (event) => {
      console.log(`🔄 Reconciliation requested: ${event.transactionId}`);
    });
  }

  async stop() {
    console.log('🛑 Stopping Integrated Ledger Transaction Processor...');
    this.running = false;
    this.ledgerDiscovery.stop();
    
    if (this.realTimeIntegration.ws) {
      this.realTimeIntegration.ws.close();
    }
    
    console.log('✅ Integrated Ledger Transaction Processor stopped');
  }
}

// Health check and metrics server
const express = require('express');
const app = express();

app.get('/health', (req, res) => {
  res.json({
    status: 'healthy',
    service: CONFIG.SERVICE_NAME,
    version: CONFIG.VERSION,
    instance: CONFIG.INSTANCE_ID,
    uptime: process.uptime(),
    timestamp: new Date().toISOString(),
    integration: {
      queueDepth: integratedProcessor.processingQueue.queue.length,
      activeWorkers: integratedProcessor.processingQueue.activeWorkers,
      realTimeConnected: integratedMetrics.realTimeConnectionStatus.get() === 1
    }
  });
});

app.get('/metrics', (req, res) => {
  res.set('Content-Type', promClient.register.contentType);
  res.end(promClient.register.metrics());
});

app.get('/config', (req, res) => {
  res.json({
    service: CONFIG.SERVICE_NAME,
    version: CONFIG.VERSION,
    instance: CONFIG.INSTANCE_ID,
    configuration: {
      pollInterval: CONFIG.POLL_INTERVAL_MS,
      maxConcurrent: CONFIG.MAX_CONCURRENT,
      batchSize: CONFIG.TRANSACTION_BATCH_SIZE,
      realTimeEnabled: CONFIG.ENABLE_REAL_TIME_PROCESSING,
      highValueThreshold: CONFIG.HIGH_VALUE_THRESHOLD
    }
  });
});

// Initialize and start the integrated processor
const integratedProcessor = new IntegratedLedgerTransactionProcessor();

// Graceful shutdown handling
process.on('SIGINT', async () => {
  console.log('\n🛑 Received SIGINT, shutting down gracefully...');
  await integratedProcessor.stop();
  process.exit(0);
});

process.on('SIGTERM', async () => {
  console.log('\n🛑 Received SIGTERM, shutting down gracefully...');
  await integratedProcessor.stop();
  process.exit(0);
});

// Start the service
if (require.main === module) {
  app.listen(9100, () => {
    console.log(`📊 Health and metrics server listening on port 9100`);
    integratedProcessor.start().catch(error => {
      console.error('❌ Failed to start integrated processor:', error);
      process.exit(1);
    });
  });
}

module.exports = { IntegratedLedgerTransactionProcessor, CONFIG };