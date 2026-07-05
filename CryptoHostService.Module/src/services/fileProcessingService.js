/**
 * CryptoHost File Processing Service - Production Implementation
 * Integrates with KoreSafe for quantum-protected file processing and financial document handling
 * 
 * Patented Technology: Livinci Codex • General Benjii • KoreID
 */

const axios = require('axios');
const crypto = require('crypto');
const logger = require('../utils/logger');
const { getBearerToken } = require('../utils/jwtHelper');

// Production endpoints
const KORESAFE_ENDPOINT = process.env.KORESAFE_ENDPOINT || 'https://koresafe.korenet.cloud';
const FABRIC_ENDPOINT = process.env.FABRIC_DATA_ENDPOINT || 'https://fabric.korenet.cloud';
const API_ENDPOINT = process.env.KORENET_API_ENDPOINT || 'https://api.korenet.cloud';

const TIMEOUT_MS = 60000;

// Supported file types for financial document processing
const SUPPORTED_FILE_TYPES = {
  CEF: { extension: '.cef', mime: 'application/x-cef', description: 'Compliance Exchange Format' },
  FIN: { extension: '.fin', mime: 'application/x-fin', description: 'Financial Interchange Format' },
  DLL: { extension: '.dll', mime: 'application/x-dll', description: 'Dynamic Link Library' },
  MT103: { extension: '.mt103', mime: 'text/plain', description: 'SWIFT MT103 Message' },
  PACS008: { extension: '.xml', mime: 'application/xml', description: 'ISO 20022 PACS.008' },
  PDF: { extension: '.pdf', mime: 'application/pdf', description: 'PDF Document' }
};

/**
 * Generate KoreID for file processing entities
 */
function generateKoreId(prefix = 'FILE') {
  const timestamp = Date.now().toString(36).toUpperCase();
  const random = crypto.randomBytes(8).toString('hex').toUpperCase();
  return `${prefix}-${timestamp}-${random}`;
}

/**
 * Generate LICK HMAC signature for internal service communication
 */
function generateLickSignature(body, timestamp) {
  const lickSecret = process.env.KORE_LICK_HMAC_KEY || '';
  if (!lickSecret) {
    return null;
  }
  
  const payload = JSON.stringify(body, null, 0) + timestamp;
  return crypto.createHmac('sha256', lickSecret).update(payload).digest('hex');
}

/**
 * Calculate file hash for integrity verification
 */
function calculateFileHash(content) {
  return crypto.createHash('sha256').update(content).digest('hex');
}

class FileProcessingService {
  constructor() {
    this.processingCache = new Map();
  }

  /**
   * Decrypt KoreSafe protected transaction via KoreSafe API
   */
  async decryptKoresafeTransaction(transactionId, fileContent, quantumSeal, sessionId) {
    const processingId = generateKoreId('KSAFE');
    const timestamp = Math.floor(Date.now() / 1000).toString();
    
    try {
      logger.info(`Processing KoreSafe transaction: ${transactionId} (Processing ID: ${processingId})`);
      
      // Calculate content hash for verification
      const contentHash = calculateFileHash(fileContent);
      
      const requestBody = {
        processing_id: processingId,
        transaction_id: transactionId,
        session_id: sessionId,
        quantum_seal: quantumSeal,
        content_hash: contentHash,
        content_size: fileContent.length,
        operation: 'decrypt'
      };

      const headers = {
        'Content-Type': 'application/json',
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-fileprocessing/v7.7.7',
        'X-Sentinel-Trace': crypto.randomUUID(),
        'X-KoreSafe-Session': sessionId
      };

      const lickSig = generateLickSignature(requestBody, timestamp);
      if (lickSig) {
        headers['x-lick-ts'] = timestamp;
        headers['x-lick-sig'] = lickSig;
      }

      // Call KoreSafe decryption API
      const response = await axios.post(
        `${KORESAFE_ENDPOINT}/api/koresafe/decrypt`,
        {
          ...requestBody,
          encrypted_content: fileContent.toString('base64')
        },
        { headers, timeout: TIMEOUT_MS }
      );

      if (response.data) {
        const result = {
          processing_id: processingId,
          transaction_id: transactionId,
          session_id: sessionId,
          quantum_seal: quantumSeal,
          decryption_successful: response.data.success !== false,
          processed_content: response.data.decrypted_content || null,
          koresafe_verified: response.data.verified || false,
          timestamp: new Date().toISOString(),
          quantum_signature: response.data.quantum_signature,
          integrity_hash: response.data.integrity_hash || contentHash,
          fabric_reference: response.data.fabric_reference
        };

        this.processingCache.set(processingId, result);
        logger.info(`KoreSafe decryption completed: ${processingId} - Success: ${result.decryption_successful}`);
        
        return result;
      }

      throw new Error(response.data?.error || 'KoreSafe decryption failed');

    } catch (error) {
      if (error.code === 'ECONNREFUSED' || error.code === 'ENOTFOUND' || error.response?.status >= 500) {
        logger.warn(`KoreSafe API unavailable, attempting fallback: ${error.message}`);
        return await this._decryptViaFabricFallback(processingId, transactionId, fileContent, quantumSeal, sessionId);
      }
      
      logger.error('KoreSafe transaction processing failed:', error.message);
      return {
        processing_id: processingId,
        transaction_id: transactionId,
        session_id: sessionId,
        quantum_seal: quantumSeal,
        decryption_successful: false,
        error: error.message,
        timestamp: new Date().toISOString()
      };
    }
  }

  /**
   * Fallback: Process via Fabric.Data API
   */
  async _decryptViaFabricFallback(processingId, transactionId, fileContent, quantumSeal, sessionId) {
    try {
      const headers = {
        'Content-Type': 'application/json',
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-fileprocessing/v7.7.7'
      };

      const response = await axios.post(
        `${API_ENDPOINT}/api/koresafe/process`,
        {
          processing_id: processingId,
          transaction_id: transactionId,
          session_id: sessionId,
          quantum_seal: quantumSeal,
          content: fileContent.toString('base64'),
          operation: 'decrypt'
        },
        { headers, timeout: TIMEOUT_MS }
      );

      const result = {
        processing_id: processingId,
        transaction_id: transactionId,
        session_id: sessionId,
        quantum_seal: quantumSeal,
        decryption_successful: response.data?.success !== false,
        processed_content: response.data?.processed_content || null,
        koresafe_verified: response.data?.verified || false,
        timestamp: new Date().toISOString(),
        fallback_mode: true
      };

      this.processingCache.set(processingId, result);
      logger.info(`KoreSafe fallback processing completed: ${processingId}`);
      
      return result;

    } catch (error) {
      logger.error('Fabric fallback processing failed:', error.message);
      return {
        processing_id: processingId,
        transaction_id: transactionId,
        decryption_successful: false,
        error: `Processing failed: ${error.message}`,
        timestamp: new Date().toISOString()
      };
    }
  }

  /**
   * Get KoreSafe system status from production API
   */
  async getKoresafeSystemStatus() {
    try {
      const headers = {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-fileprocessing/v7.7.7'
      };

      const response = await axios.get(
        `${KORESAFE_ENDPOINT}/api/koresafe/status`,
        { headers, timeout: 10000 }
      );

      if (response.data) {
        return {
          status: response.data.status || 'unknown',
          version: response.data.version || 'unknown',
          connections: response.data.connections || 'unknown',
          quantum_module: response.data.quantum_module || 'unknown',
          encryption_strength: response.data.encryption_strength || 'unknown',
          last_check: new Date().toISOString(),
          uptime: response.data.uptime,
          active_sessions: response.data.active_sessions || 0
        };
      }

      throw new Error('Status unavailable');

    } catch (error) {
      logger.error('KoreSafe status check failed:', error.message);
      return {
        status: 'unavailable',
        error: error.message,
        last_check: new Date().toISOString()
      };
    }
  }

  /**
   * Process financial document via KoreNet document processing API
   */
  async processFinancialDocument(fileContent, fileType, options = {}) {
    const processingId = generateKoreId('DOC');
    const timestamp = Math.floor(Date.now() / 1000).toString();
    
    try {
      logger.info(`Processing financial document: ${processingId} (Type: ${fileType})`);
      
      // Validate file type
      const normalizedType = fileType.toUpperCase().replace('.', '');
      const typeConfig = SUPPORTED_FILE_TYPES[normalizedType];
      
      if (!typeConfig && !options.allowUnknownType) {
        logger.warn(`Unknown file type: ${fileType}, proceeding with generic processing`);
      }

      const contentHash = calculateFileHash(fileContent);
      
      const requestBody = {
        processing_id: processingId,
        file_type: normalizedType,
        content_hash: contentHash,
        content_size: fileContent.length,
        vault_id: options.vault_id,
        transaction_id: options.transaction_id,
        require_compliance_check: options.require_compliance !== false,
        require_quantum_protection: options.quantum_protection !== false
      };

      const headers = {
        'Content-Type': 'application/json',
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-fileprocessing/v7.7.7',
        'X-Sentinel-Trace': crypto.randomUUID()
      };

      const lickSig = generateLickSignature(requestBody, timestamp);
      if (lickSig) {
        headers['x-lick-ts'] = timestamp;
        headers['x-lick-sig'] = lickSig;
      }

      // Call document processing API
      const response = await axios.post(
        `${API_ENDPOINT}/api/documents/process`,
        {
          ...requestBody,
          content: fileContent.toString('base64')
        },
        { headers, timeout: TIMEOUT_MS }
      );

      if (response.data) {
        const processedDocument = {
          processing_id: processingId,
          file_type: normalizedType,
          file_type_description: typeConfig?.description || 'Unknown Format',
          size: fileContent.length,
          content_hash: contentHash,
          processed: response.data.processed !== false,
          quantum_protected: response.data.quantum_protected || false,
          compliance_verified: response.data.compliance_verified || false,
          timestamp: new Date().toISOString(),
          extracted_data: response.data.extracted_data || null,
          validation_results: response.data.validation_results || [],
          fabric_reference: response.data.fabric_reference,
          storage_reference: response.data.storage_reference
        };

        this.processingCache.set(processingId, processedDocument);
        logger.info(`Document processing completed: ${processingId} - Processed: ${processedDocument.processed}`);
        
        return processedDocument;
      }

      throw new Error(response.data?.error || 'Document processing failed');

    } catch (error) {
      if (error.code === 'ECONNREFUSED' || error.code === 'ENOTFOUND' || error.response?.status >= 500) {
        logger.warn(`Document API unavailable, using local processing: ${error.message}`);
        return await this._processDocumentLocally(processingId, fileContent, fileType, options);
      }
      
      logger.error('Financial document processing failed:', error.message);
      return {
        processing_id: processingId,
        file_type: fileType,
        size: fileContent.length,
        processed: false,
        error: error.message,
        timestamp: new Date().toISOString()
      };
    }
  }

  /**
   * Local document processing fallback
   */
  async _processDocumentLocally(processingId, fileContent, fileType, options) {
    try {
      const normalizedType = fileType.toUpperCase().replace('.', '');
      const contentHash = calculateFileHash(fileContent);
      
      let extractedData = null;
      let validationResults = [];

      // Parse based on file type
      switch (normalizedType) {
        case 'MT103':
        case 'FIN':
          extractedData = this._parseMT103(fileContent);
          validationResults = this._validateSWIFTMessage(extractedData);
          break;
        case 'PACS008':
        case 'XML':
          extractedData = this._parseXML(fileContent);
          validationResults = this._validateISO20022(extractedData);
          break;
        case 'CEF':
          extractedData = this._parseCEF(fileContent);
          break;
        default:
          extractedData = { raw_content_preview: fileContent.slice(0, 1000).toString('utf8') };
      }

      const processedDocument = {
        processing_id: processingId,
        file_type: normalizedType,
        size: fileContent.length,
        content_hash: contentHash,
        processed: true,
        quantum_protected: false,
        compliance_verified: false,
        timestamp: new Date().toISOString(),
        extracted_data: extractedData,
        validation_results: validationResults,
        fallback_mode: true,
        note: 'Processed locally - API unavailable'
      };

      this.processingCache.set(processingId, processedDocument);
      logger.info(`Local document processing completed: ${processingId}`);
      
      return processedDocument;

    } catch (error) {
      logger.error('Local document processing failed:', error.message);
      return {
        processing_id: processingId,
        file_type: fileType,
        processed: false,
        error: error.message,
        timestamp: new Date().toISOString()
      };
    }
  }

  /**
   * Parse MT103 SWIFT message
   */
  _parseMT103(content) {
    try {
      const text = content.toString('utf8');
      const fields = {};
      
      // Extract common MT103 fields
      const fieldPatterns = {
        sender_reference: /:20:([^\r\n]+)/,
        bank_operation_code: /:23B:([^\r\n]+)/,
        value_date_currency_amount: /:32A:([^\r\n]+)/,
        ordering_customer: /:50[AFK]:([^\r\n]+)/,
        beneficiary_customer: /:59[A]?:([^\r\n]+)/,
        remittance_info: /:70:([^\r\n]+)/,
        charges: /:71A:([^\r\n]+)/,
        sender_to_receiver_info: /:72:([^\r\n]+)/
      };

      for (const [key, pattern] of Object.entries(fieldPatterns)) {
        const match = text.match(pattern);
        if (match) {
          fields[key] = match[1].trim();
        }
      }

      // Extract UETR if present (Block 3, Tag 121)
      const uetrMatch = text.match(/\{121:([a-f0-9-]+)\}/i);
      if (uetrMatch) {
        fields.uetr = uetrMatch[1];
      }

      return {
        message_type: 'MT103',
        fields: fields,
        raw_length: text.length
      };

    } catch (error) {
      logger.error('MT103 parsing failed:', error.message);
      return { parse_error: error.message };
    }
  }

  /**
   * Parse XML document (ISO 20022)
   */
  _parseXML(content) {
    try {
      const text = content.toString('utf8');
      
      // Basic XML structure extraction
      const rootMatch = text.match(/<([a-zA-Z0-9:]+)[^>]*>/);
      const rootElement = rootMatch ? rootMatch[1] : 'unknown';

      // Extract common ISO 20022 elements
      const elements = {};
      const elementPatterns = {
        message_id: /<MsgId>([^<]+)<\/MsgId>/,
        creation_datetime: /<CreDtTm>([^<]+)<\/CreDtTm>/,
        instructed_amount: /<InstdAmt[^>]*>([^<]+)<\/InstdAmt>/,
        currency: /<InstdAmt[^>]*Ccy="([^"]+)"/,
        debtor_name: /<Dbtr>.*?<Nm>([^<]+)<\/Nm>/s,
        creditor_name: /<Cdtr>.*?<Nm>([^<]+)<\/Nm>/s,
        end_to_end_id: /<EndToEndId>([^<]+)<\/EndToEndId>/
      };

      for (const [key, pattern] of Object.entries(elementPatterns)) {
        const match = text.match(pattern);
        if (match) {
          elements[key] = match[1].trim();
        }
      }

      return {
        message_type: 'ISO20022',
        root_element: rootElement,
        elements: elements,
        raw_length: text.length
      };

    } catch (error) {
      logger.error('XML parsing failed:', error.message);
      return { parse_error: error.message };
    }
  }

  /**
   * Parse CEF (Compliance Exchange Format) document
   */
  _parseCEF(content) {
    try {
      const text = content.toString('utf8');
      const lines = text.split('\n');
      const fields = {};

      for (const line of lines) {
        const [key, ...valueParts] = line.split('=');
        if (key && valueParts.length > 0) {
          fields[key.trim()] = valueParts.join('=').trim();
        }
      }

      return {
        format: 'CEF',
        field_count: Object.keys(fields).length,
        fields: fields
      };

    } catch (error) {
      logger.error('CEF parsing failed:', error.message);
      return { parse_error: error.message };
    }
  }

  /**
   * Validate SWIFT message structure
   */
  _validateSWIFTMessage(parsedData) {
    const results = [];
    
    if (!parsedData || parsedData.parse_error) {
      results.push({ field: 'structure', valid: false, message: 'Failed to parse message' });
      return results;
    }

    const requiredFields = ['sender_reference', 'value_date_currency_amount'];
    for (const field of requiredFields) {
      if (parsedData.fields && parsedData.fields[field]) {
        results.push({ field, valid: true, message: 'Present' });
      } else {
        results.push({ field, valid: false, message: 'Missing required field' });
      }
    }

    return results;
  }

  /**
   * Validate ISO 20022 message structure
   */
  _validateISO20022(parsedData) {
    const results = [];
    
    if (!parsedData || parsedData.parse_error) {
      results.push({ field: 'structure', valid: false, message: 'Failed to parse message' });
      return results;
    }

    const requiredElements = ['message_id', 'creation_datetime'];
    for (const element of requiredElements) {
      if (parsedData.elements && parsedData.elements[element]) {
        results.push({ element, valid: true, message: 'Present' });
      } else {
        results.push({ element, valid: false, message: 'Missing required element' });
      }
    }

    return results;
  }

  /**
   * Get processing status by ID
   */
  async getProcessingStatus(processingId) {
    // Check cache first
    if (this.processingCache.has(processingId)) {
      return this.processingCache.get(processingId);
    }

    try {
      const headers = {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-fileprocessing/v7.7.7'
      };

      const response = await axios.get(
        `${API_ENDPOINT}/api/documents/status/${processingId}`,
        { headers, timeout: 10000 }
      );

      if (response.data) {
        this.processingCache.set(processingId, response.data);
        return response.data;
      }

      return { processing_id: processingId, status: 'not_found' };

    } catch (error) {
      logger.error('Processing status check failed:', error.message);
      return {
        processing_id: processingId,
        status: 'error',
        error: error.message
      };
    }
  }
}

module.exports = new FileProcessingService();
