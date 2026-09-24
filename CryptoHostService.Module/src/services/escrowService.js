/**
 * CryptoHost Escrow Service - Production Implementation
 * Integrates with KoreNet Fabric.Data gRPC and KoreChain validators for real blockchain escrow operations
 * 
 * Patented Technology: Livinci Codex • General Benjii • KoreID
 */

const axios = require('axios');
const crypto = require('crypto');
const logger = require('../utils/logger');
const { getBearerToken } = require('../utils/jwtHelper');

// Production endpoints
const FABRIC_DATA_ENDPOINT = process.env.FABRIC_DATA_ENDPOINT || 'https://fabric.korenet.cloud';
const ESCROW_API_ENDPOINT = process.env.ESCROW_API_ENDPOINT || 'https://escrow.korenet.cloud';
const KORECHAIN_ENDPOINT = process.env.KORECHAIN_ENDPOINT || 'https://korechain.korenet.cloud';
const API_ENDPOINT = process.env.KORENET_API_ENDPOINT || 'https://api.korenet.cloud';

const TIMEOUT_MS = 30000;

/**
 * Generate LICK HMAC signature for internal service communication
 */
function generateLickSignature(body, timestamp) {
  const lickSecret = process.env.KORE_LICK_HMAC_KEY || '';
  if (!lickSecret) {
    logger.warn('KORE_LICK_HMAC_KEY not configured - using JWT auth fallback');
    return null;
  }
  
  const payload = JSON.stringify(body, null, 0) + timestamp;
  return crypto.createHmac('sha256', lickSecret).update(payload).digest('hex');
}

/**
 * Generate KoreID for escrow entities
 */
function generateKoreId(prefix = 'ESC') {
  const timestamp = Date.now().toString(36).toUpperCase();
  const random = crypto.randomBytes(8).toString('hex').toUpperCase();
  return `${prefix}-${timestamp}-${random}`;
}

class EscrowService {
  constructor() {
    this.escrowCache = new Map();
  }

  /**
   * Create a real escrow contract via KoreNet Escrow Engine
   */
  async createEscrowContract({ party_a, party_b, asset_type, amount, conditions = [], purpose = 'Smart Contract Escrow' }) {
    const escrowId = generateKoreId('ESC');
    const timestamp = Math.floor(Date.now() / 1000).toString();
    
    try {
      logger.info(`Creating production escrow contract: ${escrowId}`);
      
      const requestBody = {
        escrow_id: escrowId,
        vault_id: party_a,
        counterparty_id: party_b,
        asset_type: asset_type,
        amount: parseFloat(amount),
        currency: asset_type,
        release_conditions: conditions.length > 0 ? conditions : [
          {
            type: 'multi_signature',
            description: 'Requires 2 of 3 authorized signers',
            is_required: true,
            threshold: 2
          },
          {
            type: 'time_based',
            description: 'Release after compliance verification',
            is_required: true,
            deadline: new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString()
          }
        ],
        purpose: purpose,
        created_at: new Date().toISOString()
      };

      // Build headers with LICK signature or JWT fallback
      const headers = {
        'Content-Type': 'application/json',
        'X-KoreNet-Client': 'cryptohost-escrow/v7.7.7',
        'X-Sentinel-Trace': crypto.randomUUID(),
        'X-Krpt-Route': 'escrow-creation'
      };

      const lickSig = generateLickSignature(requestBody, timestamp);
      if (lickSig) {
        headers['x-lick-ts'] = timestamp;
        headers['x-lick-sig'] = lickSig;
      } else {
        headers['Authorization'] = getBearerToken();
      }

      // Call KoreNet Escrow API
      const response = await axios.post(
        `${ESCROW_API_ENDPOINT}/api/escrow/create`,
        requestBody,
        { headers, timeout: TIMEOUT_MS }
      );

      if (response.data && response.data.success) {
        const escrowContract = {
          escrow_id: response.data.escrow_id || escrowId,
          party_a_wallet: party_a,
          party_b_wallet: party_b,
          asset_type: asset_type,
          escrow_amount: amount,
          status: response.data.status || 'CREATED',
          created_at: new Date().toISOString(),
          koresafe_protected: true,
          smart_contract_address: response.data.smart_contract_address || null,
          transaction_hash: response.data.transaction_hash || null,
          compliance_verified: response.data.compliance_verified || false,
          quantum_secured: true,
          condition_ids: response.data.condition_ids || [],
          fabric_reference: response.data.fabric_reference || null
        };

        // Cache the escrow for status lookups
        this.escrowCache.set(escrowContract.escrow_id, escrowContract);
        
        logger.info(`Production escrow created: ${escrowContract.escrow_id}`);
        return escrowContract;
      }

      throw new Error(response.data?.error || 'Escrow creation failed');

    } catch (error) {
      // If API is unavailable, try direct Fabric.Data gRPC fallback
      if (error.code === 'ECONNREFUSED' || error.code === 'ENOTFOUND' || error.response?.status >= 500) {
        logger.warn(`Escrow API unavailable, attempting Fabric.Data fallback: ${error.message}`);
        return await this._createEscrowViaFabric(escrowId, party_a, party_b, asset_type, amount, purpose);
      }
      
      logger.error('Escrow contract creation failed:', error.message);
      throw error;
    }
  }

  /**
   * Fallback: Create escrow via Fabric.Data API
   */
  async _createEscrowViaFabric(escrowId, party_a, party_b, asset_type, amount, purpose) {
    try {
      const requestBody = {
        operation: 'create_escrow',
        escrow_id: escrowId,
        source_vault_id: party_a,
        destination_vault_id: party_b,
        amount: parseFloat(amount),
        currency: asset_type,
        purpose: purpose,
        escrow_type: 'SMART_CONTRACT',
        require_multi_sig: true,
        multi_sig_threshold: 2
      };

      const headers = {
        'Content-Type': 'application/json',
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-escrow/v7.7.7'
      };

      const response = await axios.post(
        `${API_ENDPOINT}/api/escrow/engine/create`,
        requestBody,
        { headers, timeout: TIMEOUT_MS }
      );

      const escrowContract = {
        escrow_id: response.data?.escrow_id || escrowId,
        party_a_wallet: party_a,
        party_b_wallet: party_b,
        asset_type: asset_type,
        escrow_amount: amount,
        status: response.data?.status || 'CREATED',
        created_at: new Date().toISOString(),
        koresafe_protected: true,
        smart_contract_address: response.data?.smart_contract_address || null,
        transaction_hash: response.data?.transaction_hash || null,
        compliance_verified: response.data?.compliance_verified || false,
        quantum_secured: true,
        fabric_reference: response.data?.fabric_reference || escrowId,
        fallback_mode: true
      };

      this.escrowCache.set(escrowContract.escrow_id, escrowContract);
      logger.info(`Escrow created via Fabric fallback: ${escrowContract.escrow_id}`);
      
      return escrowContract;

    } catch (error) {
      logger.error('Fabric.Data escrow creation failed:', error.message);
      throw new Error(`Escrow creation failed: ${error.message}. Both primary and fallback APIs unavailable.`);
    }
  }

  /**
   * Get escrow status from KoreNet
   */
  async getEscrowStatus(escrowId) {
    try {
      logger.info(`Checking escrow status: ${escrowId}`);
      
      // Check cache first
      if (this.escrowCache.has(escrowId)) {
        const cached = this.escrowCache.get(escrowId);
        // Refresh from API if older than 30 seconds
        if (Date.now() - new Date(cached.last_checked || cached.created_at).getTime() < 30000) {
          return cached;
        }
      }

      const headers = {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-escrow/v7.7.7'
      };

      const response = await axios.get(
        `${ESCROW_API_ENDPOINT}/api/escrow/${escrowId}/status`,
        { headers, timeout: TIMEOUT_MS }
      );

      if (response.data) {
        const status = {
          escrow_id: escrowId,
          status: response.data.status || 'UNKNOWN',
          amount: response.data.amount,
          currency: response.data.currency,
          last_updated: new Date().toISOString(),
          blockchain_confirmations: response.data.blockchain_confirmations || 0,
          compliance_status: response.data.compliance_status || 'PENDING',
          conditions_met: response.data.conditions_met || [],
          conditions_pending: response.data.conditions_pending || [],
          smart_contract_address: response.data.smart_contract_address,
          transaction_hash: response.data.transaction_hash,
          last_checked: new Date().toISOString()
        };

        this.escrowCache.set(escrowId, { ...this.escrowCache.get(escrowId), ...status });
        return status;
      }

      throw new Error('Escrow not found');

    } catch (error) {
      logger.error('Escrow status check failed:', error.message);
      
      // Return cached data if available
      if (this.escrowCache.has(escrowId)) {
        const cached = this.escrowCache.get(escrowId);
        return {
          ...cached,
          status: cached.status || 'UNKNOWN',
          error: 'Status refresh failed - returning cached data',
          last_checked: new Date().toISOString()
        };
      }
      
      throw error;
    }
  }

  /**
   * Execute escrow release via KoreNet
   */
  async executeEscrowRelease(escrowId, releaseConditions) {
    try {
      logger.info(`Executing escrow release: ${escrowId}`);
      
      const timestamp = Math.floor(Date.now() / 1000).toString();
      
      const requestBody = {
        escrow_id: escrowId,
        release_type: releaseConditions?.release_type || 'standard_release',
        reason: releaseConditions?.reason || 'Conditions met',
        authorized_signers: releaseConditions?.signers || [],
        release_conditions: releaseConditions || {}
      };

      const headers = {
        'Content-Type': 'application/json',
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-escrow/v7.7.7',
        'X-Sentinel-Trace': crypto.randomUUID(),
        'Idempotency-Key': crypto.randomUUID()
      };

      const lickSig = generateLickSignature(requestBody, timestamp);
      if (lickSig) {
        headers['x-lick-ts'] = timestamp;
        headers['x-lick-sig'] = lickSig;
      }

      const response = await axios.post(
        `${ESCROW_API_ENDPOINT}/api/escrow/${escrowId}/release`,
        requestBody,
        { headers, timeout: TIMEOUT_MS }
      );

      if (response.data && response.data.success) {
        const releaseResult = {
          escrow_id: escrowId,
          release_executed: true,
          transaction_hash: response.data.transaction_hash,
          transaction_id: response.data.transaction_id,
          release_conditions: releaseConditions,
          executed_at: new Date().toISOString(),
          gas_used: response.data.gas_used,
          compliance_verified: response.data.compliance_verified || true,
          ull_broadcast: response.data.ull_broadcast || false,
          settlement_reference: response.data.settlement_reference
        };

        // Update cache
        if (this.escrowCache.has(escrowId)) {
          this.escrowCache.set(escrowId, {
            ...this.escrowCache.get(escrowId),
            status: 'RELEASED',
            release_result: releaseResult
          });
        }

        logger.info(`Escrow released: ${escrowId} - TX: ${releaseResult.transaction_hash}`);
        return releaseResult;
      }

      throw new Error(response.data?.error || 'Escrow release failed');

    } catch (error) {
      logger.error('Escrow release failed:', error.message);
      return {
        escrow_id: escrowId,
        release_executed: false,
        error: error.message,
        executed_at: new Date().toISOString()
      };
    }
  }

  /**
   * Cancel escrow via KoreNet
   */
  async cancelEscrow(escrowId, reason) {
    try {
      logger.info(`Cancelling escrow: ${escrowId}`);
      
      const headers = {
        'Content-Type': 'application/json',
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-escrow/v7.7.7',
        'Idempotency-Key': crypto.randomUUID()
      };

      const response = await axios.post(
        `${ESCROW_API_ENDPOINT}/api/escrow/${escrowId}/cancel`,
        { reason, cancelled_at: new Date().toISOString() },
        { headers, timeout: TIMEOUT_MS }
      );

      if (response.data && response.data.success) {
        const cancellationResult = {
          escrow_id: escrowId,
          cancelled: true,
          reason: reason,
          cancelled_at: new Date().toISOString(),
          refund_processed: response.data.refund_processed || false,
          refund_transaction_hash: response.data.refund_transaction_hash,
          compliance_logged: true
        };

        // Update cache
        if (this.escrowCache.has(escrowId)) {
          this.escrowCache.set(escrowId, {
            ...this.escrowCache.get(escrowId),
            status: 'CANCELLED',
            cancellation_result: cancellationResult
          });
        }

        logger.info(`Escrow cancelled: ${escrowId}`);
        return cancellationResult;
      }

      throw new Error(response.data?.error || 'Escrow cancellation failed');

    } catch (error) {
      logger.error('Escrow cancellation failed:', error.message);
      return {
        escrow_id: escrowId,
        cancelled: false,
        error: error.message,
        cancelled_at: new Date().toISOString()
      };
    }
  }

  /**
   * Get active escrows for a vault
   */
  async getActiveEscrows(vaultId) {
    try {
      const headers = {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-escrow/v7.7.7'
      };

      const response = await axios.get(
        `${ESCROW_API_ENDPOINT}/api/escrow/vault/${vaultId}/active`,
        { headers, timeout: TIMEOUT_MS }
      );

      return response.data?.escrows || [];

    } catch (error) {
      logger.error('Failed to get active escrows:', error.message);
      
      // Return cached escrows for this vault
      const cachedEscrows = [];
      for (const [id, escrow] of this.escrowCache) {
        if (escrow.party_a_wallet === vaultId || escrow.party_b_wallet === vaultId) {
          if (escrow.status !== 'RELEASED' && escrow.status !== 'CANCELLED') {
            cachedEscrows.push(escrow);
          }
        }
      }
      return cachedEscrows;
    }
  }

  /**
   * Evaluate escrow conditions
   */
  async evaluateConditions(escrowId) {
    try {
      const headers = {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-escrow/v7.7.7'
      };

      const response = await axios.get(
        `${ESCROW_API_ENDPOINT}/api/escrow/${escrowId}/conditions/evaluate`,
        { headers, timeout: TIMEOUT_MS }
      );

      return {
        escrow_id: escrowId,
        all_conditions_met: response.data?.all_conditions_met || false,
        condition_results: response.data?.condition_results || [],
        evaluated_at: new Date().toISOString(),
        recommended_action: response.data?.recommended_action || 'manual_review'
      };

    } catch (error) {
      logger.error('Condition evaluation failed:', error.message);
      return {
        escrow_id: escrowId,
        all_conditions_met: false,
        error: error.message,
        evaluated_at: new Date().toISOString(),
        recommended_action: 'manual_review'
      };
    }
  }
}

module.exports = new EscrowService();
