/**
 * CryptoHost Compliance Service - Production Implementation
 * Integrates with KoreNet RegulatoryComplianceService for real AML/KYC/sanctions validation
 * 
 * Patented Technology: Livinci Codex • General Benjii • KoreID
 */

const axios = require('axios');
const crypto = require('crypto');
const logger = require('../utils/logger');
const { getBearerToken } = require('../utils/jwtHelper');

// Production endpoints
const COMPLIANCE_API_ENDPOINT = process.env.COMPLIANCE_API_ENDPOINT || 'https://api.korenet.cloud';
const KOREGUARD_ENDPOINT = process.env.KOREGUARD_ENDPOINT || 'https://koreguard.korenet.cloud';
const SENTINEL_ENDPOINT = process.env.SENTINEL_ENDPOINT || 'https://sentinel.korenet.cloud';
const FABRIC_ENDPOINT = process.env.FABRIC_DATA_ENDPOINT || 'https://fabric.korenet.cloud';

const TIMEOUT_MS = 30000;

// Supported compliance frameworks
const COMPLIANCE_FRAMEWORKS = [
  'ISO 27001',
  'SOC 2 Type II',
  'PCI DSS',
  'GDPR',
  'CCPA',
  'Basel III',
  'FATF Travel Rule',
  'OFAC Sanctions',
  'SARB Regulations',
  'FIC Compliance'
];

// Jurisdiction types matching Common.Fabric
const JURISDICTION_TYPES = {
  SARB: 'SARB',
  ITHALA: 'Ithala',
  BARCLAYS: 'Barclays',
  OMAN: 'Oman',
  PHILIPPINES: 'Philippines',
  HONG_KONG: 'HongKong',
  INTERNATIONAL: 'International'
};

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
 * Generate KoreID for compliance entities
 */
function generateKoreId(prefix = 'COMP') {
  const timestamp = Date.now().toString(36).toUpperCase();
  const random = crypto.randomBytes(8).toString('hex').toUpperCase();
  return `${prefix}-${timestamp}-${random}`;
}

class ComplianceService {
  constructor() {
    this.complianceFrameworks = COMPLIANCE_FRAMEWORKS;
    this.complianceCache = new Map();
    this.auditTrailCache = new Map();
  }

  /**
   * Submit compliance report via KoreNet Compliance API
   */
  async submitComplianceReport({ compliance_notes, timestamp, vault_id, transaction_id, jurisdiction }) {
    const reportId = generateKoreId('COMP-RPT');
    const requestTimestamp = Math.floor(Date.now() / 1000).toString();
    
    try {
      logger.info(`Submitting production compliance report: ${reportId}`);
      
      const requestBody = {
        report_id: reportId,
        compliance_notes: compliance_notes,
        submitted_at: timestamp || new Date().toISOString(),
        vault_id: vault_id,
        transaction_id: transaction_id,
        jurisdiction: jurisdiction || JURISDICTION_TYPES.INTERNATIONAL,
        frameworks_validated: this.complianceFrameworks,
        report_type: 'TRANSACTION_COMPLIANCE'
      };

      const headers = {
        'Content-Type': 'application/json',
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-compliance/v7.7.7',
        'X-Sentinel-Trace': crypto.randomUUID()
      };

      const lickSig = generateLickSignature(requestBody, requestTimestamp);
      if (lickSig) {
        headers['x-lick-ts'] = requestTimestamp;
        headers['x-lick-sig'] = lickSig;
      }

      // Submit to KoreNet Compliance API
      const response = await axios.post(
        `${COMPLIANCE_API_ENDPOINT}/api/compliance/report/submit`,
        requestBody,
        { headers, timeout: TIMEOUT_MS }
      );

      if (response.data) {
        const complianceReport = {
          report_id: response.data.report_id || reportId,
          compliance_notes: compliance_notes,
          submitted_at: timestamp || new Date().toISOString(),
          status: response.data.status || 'SUBMITTED',
          compliance_frameworks: this.complianceFrameworks,
          koresafe_verified: response.data.koresafe_verified || false,
          audit_trail_generated: response.data.audit_trail_generated || false,
          regulatory_approval: response.data.regulatory_approval || 'PENDING',
          fabric_reference: response.data.fabric_reference,
          validation_results: response.data.validation_results || []
        };

        this.complianceCache.set(reportId, complianceReport);
        logger.info(`Production compliance report submitted: ${reportId}`);
        
        return complianceReport;
      }

      throw new Error(response.data?.error || 'Compliance report submission failed');

    } catch (error) {
      if (error.code === 'ECONNREFUSED' || error.code === 'ENOTFOUND' || error.response?.status >= 500) {
        logger.warn(`Compliance API unavailable, using fallback: ${error.message}`);
        return await this._submitComplianceReportFallback(reportId, compliance_notes, timestamp, vault_id, jurisdiction);
      }
      
      logger.error('Compliance report submission failed:', error.message);
      throw error;
    }
  }

  /**
   * Fallback: Submit compliance report via Fabric.Data
   */
  async _submitComplianceReportFallback(reportId, compliance_notes, timestamp, vault_id, jurisdiction) {
    try {
      const headers = {
        'Content-Type': 'application/json',
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-compliance/v7.7.7'
      };

      const response = await axios.post(
        `${FABRIC_ENDPOINT}/api/audit/compliance-report`,
        {
          report_id: reportId,
          compliance_notes,
          timestamp: timestamp || new Date().toISOString(),
          vault_id,
          jurisdiction,
          source: 'cryptohost'
        },
        { headers, timeout: TIMEOUT_MS }
      );

      const complianceReport = {
        report_id: reportId,
        compliance_notes: compliance_notes,
        submitted_at: timestamp || new Date().toISOString(),
        status: 'SUBMITTED',
        compliance_frameworks: this.complianceFrameworks,
        koresafe_verified: false,
        audit_trail_generated: true,
        regulatory_approval: 'PENDING',
        fallback_mode: true
      };

      this.complianceCache.set(reportId, complianceReport);
      logger.info(`Compliance report submitted via fallback: ${reportId}`);
      
      return complianceReport;

    } catch (error) {
      logger.error('Fallback compliance submission failed:', error.message);
      throw new Error(`Compliance submission failed: ${error.message}`);
    }
  }

  /**
   * Validate transaction compliance via KoreNet RegulatoryComplianceService
   */
  async validateCompliance(transactionData) {
    const validationId = generateKoreId('VAL');
    
    try {
      logger.info(`Validating transaction compliance: ${validationId}`);
      
      const {
        vault_id,
        amount,
        currency,
        jurisdiction,
        operation_type,
        counterparty_id,
        source_of_funds
      } = transactionData;

      const headers = {
        'Content-Type': 'application/json',
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-compliance/v7.7.7',
        'X-Sentinel-Trace': crypto.randomUUID()
      };

      // Call KoreNet Compliance Validation API
      const [jurisdictionResult, amlResult, sanctionsResult, kycResult] = await Promise.allSettled([
        // Jurisdiction compliance check
        axios.post(
          `${COMPLIANCE_API_ENDPOINT}/api/compliance/jurisdiction/validate`,
          {
            vault_id,
            jurisdiction: jurisdiction || JURISDICTION_TYPES.INTERNATIONAL,
            operation_type: operation_type || 'transfer',
            amount: parseFloat(amount)
          },
          { headers, timeout: TIMEOUT_MS }
        ),
        // AML screening
        axios.post(
          `${KOREGUARD_ENDPOINT}/api/guard/aml/screen`,
          {
            entity_id: counterparty_id || vault_id,
            amount: parseFloat(amount),
            currency,
            source_of_funds
          },
          { headers, timeout: TIMEOUT_MS }
        ),
        // Sanctions check
        axios.post(
          `${KOREGUARD_ENDPOINT}/api/guard/sanctions/check`,
          {
            entity_id: counterparty_id || vault_id,
            jurisdiction
          },
          { headers, timeout: TIMEOUT_MS }
        ),
        // KYC verification
        axios.get(
          `${COMPLIANCE_API_ENDPOINT}/api/compliance/kyc/status/${vault_id}`,
          { headers, timeout: TIMEOUT_MS }
        )
      ]);

      // Process results
      const jurisdictionValid = jurisdictionResult.status === 'fulfilled' && 
        (jurisdictionResult.value.data?.is_compliant !== false);
      const amlCleared = amlResult.status === 'fulfilled' && 
        (amlResult.value.data?.status === 'CLEARED' || amlResult.value.data?.aml_status === 'CLEARED');
      const sanctionsCleared = sanctionsResult.status === 'fulfilled' && 
        (sanctionsResult.value.data?.cleared !== false);
      const kycVerified = kycResult.status === 'fulfilled' && 
        (kycResult.value.data?.verified !== false);

      // Calculate risk score based on results
      let riskScore = 'LOW';
      let complianceIssues = [];

      if (!jurisdictionValid) {
        riskScore = 'HIGH';
        complianceIssues.push(jurisdictionResult.value?.data?.issues || 'Jurisdiction compliance failed');
      }
      if (!amlCleared) {
        riskScore = 'HIGH';
        complianceIssues.push('AML screening flagged');
      }
      if (!sanctionsCleared) {
        riskScore = 'CRITICAL';
        complianceIssues.push('Sanctions match detected');
      }
      if (!kycVerified) {
        if (riskScore === 'LOW') riskScore = 'MEDIUM';
        complianceIssues.push('KYC verification incomplete');
      }

      const complianceValid = jurisdictionValid && amlCleared && sanctionsCleared;

      const validationResult = {
        validation_id: validationId,
        compliance_valid: complianceValid,
        frameworks_checked: this.complianceFrameworks,
        validation_timestamp: new Date().toISOString(),
        risk_score: riskScore,
        aml_status: amlCleared ? 'CLEARED' : 'FLAGGED',
        kyc_verified: kycVerified,
        sanctions_checked: true,
        sanctions_cleared: sanctionsCleared,
        jurisdiction_compliant: jurisdictionValid,
        compliance_issues: complianceIssues,
        detailed_results: {
          jurisdiction: jurisdictionResult.status === 'fulfilled' ? jurisdictionResult.value.data : { error: jurisdictionResult.reason?.message },
          aml: amlResult.status === 'fulfilled' ? amlResult.value.data : { error: amlResult.reason?.message },
          sanctions: sanctionsResult.status === 'fulfilled' ? sanctionsResult.value.data : { error: sanctionsResult.reason?.message },
          kyc: kycResult.status === 'fulfilled' ? kycResult.value.data : { error: kycResult.reason?.message }
        }
      };

      logger.info(`Compliance validation completed: ${validationId} - Valid: ${complianceValid}, Risk: ${riskScore}`);
      return validationResult;

    } catch (error) {
      logger.error('Compliance validation failed:', error.message);
      
      // Return failed validation result (not mock data)
      return {
        validation_id: validationId,
        compliance_valid: false,
        frameworks_checked: this.complianceFrameworks,
        validation_timestamp: new Date().toISOString(),
        risk_score: 'UNKNOWN',
        aml_status: 'PENDING',
        kyc_verified: false,
        sanctions_checked: false,
        error: error.message,
        compliance_issues: ['Compliance validation service unavailable']
      };
    }
  }

  /**
   * Generate audit trail via KoreNet Audit Service
   */
  async generateAuditTrail(operationId, operationType, details) {
    const auditId = generateKoreId('AUDIT');
    
    try {
      logger.info(`Generating production audit trail: ${auditId}`);
      
      const auditEntry = {
        audit_id: auditId,
        operation_id: operationId,
        operation_type: operationType,
        details: details,
        timestamp: new Date().toISOString(),
        compliance_frameworks: this.complianceFrameworks,
        source: 'cryptohost',
        sentinel_trace: crypto.randomUUID()
      };

      const headers = {
        'Content-Type': 'application/json',
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-compliance/v7.7.7',
        'X-Sentinel-Trace': auditEntry.sentinel_trace
      };

      // Submit to KoreNet Audit API
      const response = await axios.post(
        `${COMPLIANCE_API_ENDPOINT}/api/audit/trail/create`,
        auditEntry,
        { headers, timeout: TIMEOUT_MS }
      );

      if (response.data) {
        const result = {
          audit_id: response.data.audit_id || auditId,
          operation_id: operationId,
          operation_type: operationType,
          details: details,
          timestamp: new Date().toISOString(),
          compliance_frameworks: this.complianceFrameworks,
          immutable_hash: response.data.immutable_hash || this._generateHash(auditId + operationId + operationType),
          regulatory_compliant: true,
          fabric_reference: response.data.fabric_reference,
          ull_broadcast: response.data.ull_broadcast || false
        };

        this.auditTrailCache.set(auditId, result);
        logger.info(`Production audit trail generated: ${auditId}`);
        
        return result;
      }

      throw new Error('Audit trail creation failed');

    } catch (error) {
      logger.error('Audit trail generation failed:', error.message);
      
      // Create local audit entry as fallback
      const fallbackEntry = {
        audit_id: auditId,
        operation_id: operationId,
        operation_type: operationType,
        details: details,
        timestamp: new Date().toISOString(),
        compliance_frameworks: this.complianceFrameworks,
        immutable_hash: this._generateHash(auditId + operationId + operationType + Date.now()),
        regulatory_compliant: false,
        error: error.message,
        fallback_mode: true
      };

      this.auditTrailCache.set(auditId, fallbackEntry);
      return fallbackEntry;
    }
  }

  /**
   * Get compliance status from KoreNet
   */
  async getComplianceStatus(vaultId = null) {
    try {
      const headers = {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-compliance/v7.7.7'
      };

      const endpoint = vaultId 
        ? `${COMPLIANCE_API_ENDPOINT}/api/compliance/status/${vaultId}`
        : `${COMPLIANCE_API_ENDPOINT}/api/compliance/status/system`;

      const response = await axios.get(endpoint, { headers, timeout: TIMEOUT_MS });

      if (response.data) {
        return {
          overall_status: response.data.overall_status || 'UNKNOWN',
          frameworks: response.data.frameworks || this.complianceFrameworks.map(framework => ({
            name: framework,
            status: 'UNKNOWN',
            last_audit: null,
            compliance_score: null
          })),
          last_updated: response.data.last_updated || new Date().toISOString(),
          next_audit_due: response.data.next_audit_due,
          vault_id: vaultId,
          active_issues: response.data.active_issues || [],
          pending_reviews: response.data.pending_reviews || 0
        };
      }

      throw new Error('Compliance status unavailable');

    } catch (error) {
      logger.error('Compliance status check failed:', error.message);
      
      return {
        overall_status: 'UNAVAILABLE',
        frameworks: this.complianceFrameworks.map(framework => ({
          name: framework,
          status: 'UNKNOWN',
          last_audit: null,
          compliance_score: null
        })),
        last_updated: new Date().toISOString(),
        error: error.message,
        vault_id: vaultId
      };
    }
  }

  /**
   * Perform OFAC sanctions screening
   */
  async performSanctionsScreening(entityData) {
    const screeningId = generateKoreId('SANC');
    
    try {
      logger.info(`Performing OFAC sanctions screening: ${screeningId}`);
      
      const headers = {
        'Content-Type': 'application/json',
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-compliance/v7.7.7'
      };

      const response = await axios.post(
        `${KOREGUARD_ENDPOINT}/api/guard/ofac/screen`,
        {
          screening_id: screeningId,
          entity_name: entityData.name,
          entity_type: entityData.type || 'INDIVIDUAL',
          country: entityData.country,
          additional_identifiers: entityData.identifiers || []
        },
        { headers, timeout: TIMEOUT_MS }
      );

      return {
        screening_id: screeningId,
        cleared: response.data?.cleared !== false,
        match_score: response.data?.match_score || 0,
        potential_matches: response.data?.potential_matches || [],
        screening_timestamp: new Date().toISOString(),
        lists_checked: ['SDN', 'CONSOLIDATED', 'SECTORAL'],
        recommendation: response.data?.recommendation || 'PROCEED'
      };

    } catch (error) {
      logger.error('Sanctions screening failed:', error.message);
      return {
        screening_id: screeningId,
        cleared: false,
        error: error.message,
        screening_timestamp: new Date().toISOString(),
        recommendation: 'MANUAL_REVIEW'
      };
    }
  }

  /**
   * Validate FATF Travel Rule compliance
   */
  async validateTravelRule(transferData) {
    const validationId = generateKoreId('FATF');
    
    try {
      logger.info(`Validating FATF Travel Rule: ${validationId}`);
      
      const headers = {
        'Content-Type': 'application/json',
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-compliance/v7.7.7'
      };

      const response = await axios.post(
        `${COMPLIANCE_API_ENDPOINT}/api/compliance/travel-rule/validate`,
        {
          validation_id: validationId,
          originator: transferData.originator,
          beneficiary: transferData.beneficiary,
          amount: transferData.amount,
          currency: transferData.currency,
          transfer_type: transferData.transfer_type || 'CRYPTO'
        },
        { headers, timeout: TIMEOUT_MS }
      );

      return {
        validation_id: validationId,
        compliant: response.data?.compliant !== false,
        originator_verified: response.data?.originator_verified || false,
        beneficiary_verified: response.data?.beneficiary_verified || false,
        threshold_exceeded: response.data?.threshold_exceeded || false,
        required_data_present: response.data?.required_data_present || false,
        validation_timestamp: new Date().toISOString(),
        issues: response.data?.issues || []
      };

    } catch (error) {
      logger.error('Travel Rule validation failed:', error.message);
      return {
        validation_id: validationId,
        compliant: false,
        error: error.message,
        validation_timestamp: new Date().toISOString(),
        recommendation: 'MANUAL_REVIEW'
      };
    }
  }

  /**
   * Generate SHA-256 hash for audit trail
   */
  _generateHash(input) {
    return crypto.createHash('sha256').update(input).digest('hex');
  }
}

module.exports = new ComplianceService();
