const axios = require('axios');
const winston = require('winston');
const { ComplianceCheck } = require('../models');

const logger = winston.createLogger({
  level: 'info',
  format: winston.format.json(),
  transports: [new winston.transports.Console()]
});

class ComplianceService {
  constructor() {
    this.chainalysisConfig = {
      baseUrl: process.env.CHAINALYSIS_API_URL || 'https://api.chainalysis.com',
      apiKey: process.env.CHAINALYSIS_API_KEY
    };
    
    this.ellipticConfig = {
      baseUrl: process.env.ELLIPTIC_API_URL || 'https://api.elliptic.co',
      apiKey: process.env.ELLIPTIC_API_KEY
    };
    
    this.sanctionsLists = {
      ofac: process.env.OFAC_API_URL || 'https://api.treasury.gov/v2/sanctions',
      eu: process.env.EU_SANCTIONS_API_URL,
      un: process.env.UN_SANCTIONS_API_URL
    };
  }

  async performAMLCheck(address, amount, jurisdiction = 'US') {
    try {
      logger.info(`Performing AML check for address: ${address}`);
      
      const checks = await Promise.allSettled([
        this.checkChainalysis(address, amount),
        this.checkElliptic(address, amount),
        this.checkSanctionsList(address, jurisdiction),
        this.checkRiskScore(address, amount)
      ]);

      const results = {
        address,
        amount,
        jurisdiction,
        timestamp: new Date().toISOString(),
        checks: {
          chainalysis: this.extractResult(checks[0]),
          elliptic: this.extractResult(checks[1]),
          sanctions: this.extractResult(checks[2]),
          riskScore: this.extractResult(checks[3])
        }
      };

      const overallRisk = this.calculateOverallRisk(results.checks);
      results.overallRisk = overallRisk;
      results.approved = overallRisk.level !== 'HIGH';

      await this.recordComplianceCheck(results);
      
      return results;
    } catch (error) {
      logger.error('AML check failed:', error);
      throw new Error(`AML compliance check failed: ${error.message}`);
    }
  }

  async checkChainalysis(address, _amount) {
    if (!this.chainalysisConfig.apiKey) {
      return { status: 'skipped', reason: 'API key not configured' };
    }

    try {
      const response = await axios.get(
        `${this.chainalysisConfig.baseUrl}/v2/addresses/${address}`,
        {
          headers: {
            'Authorization': `Bearer ${this.chainalysisConfig.apiKey}`,
            'Content-Type': 'application/json'
          },
          timeout: 10000
        }
      );

      const data = response.data;
      return {
        status: 'completed',
        riskLevel: data.risk || 'UNKNOWN',
        categories: data.categories || [],
        exposure: data.directExposure || 0,
        indirectExposure: data.indirectExposure || 0
      };
    } catch (error) {
      logger.error('Chainalysis check failed:', error);
      return {
        status: 'failed',
        error: error.message,
        riskLevel: 'UNKNOWN'
      };
    }
  }

  async checkElliptic(address, _amount) {
    if (!this.ellipticConfig.apiKey) {
      return { status: 'skipped', reason: 'API key not configured' };
    }

    try {
      const response = await axios.post(
        `${this.ellipticConfig.baseUrl}/v2/analyses/synchronous`,
        {
          subject: {
            asset: 'bitcoin',
            hash: address,
            type: 'address'
          },
          type: 'source_of_funds'
        },
        {
          headers: {
            'Authorization': `Bearer ${this.ellipticConfig.apiKey}`,
            'Content-Type': 'application/json'
          },
          timeout: 10000
        }
      );

      const data = response.data;
      return {
        status: 'completed',
        riskScore: data.riskScore || 0,
        riskLevel: this.mapEllipticRiskLevel(data.riskScore),
        entities: data.entities || [],
        flags: data.flags || []
      };
    } catch (error) {
      logger.error('Elliptic check failed:', error);
      return {
        status: 'failed',
        error: error.message,
        riskScore: 0
      };
    }
  }

  async checkSanctionsList(address, jurisdiction) {
    try {
      const checks = [];
      
      if (jurisdiction === 'US' || jurisdiction === 'GLOBAL') {
        checks.push(this.checkOFACSanctions(address));
      }
      
      if (jurisdiction === 'EU' || jurisdiction === 'GLOBAL') {
        checks.push(this.checkEUSanctions(address));
      }
      
      if (jurisdiction === 'GLOBAL') {
        checks.push(this.checkUNSanctions(address));
      }

      const results = await Promise.allSettled(checks);
      
      const sanctionsHit = results.some(result => 
        result.status === 'fulfilled' && result.value.hit === true
      );

      return {
        status: 'completed',
        hit: sanctionsHit,
        lists: results.map(r => r.status === 'fulfilled' ? r.value : { error: r.reason }),
        jurisdiction
      };
    } catch (error) {
      logger.error('Sanctions check failed:', error);
      return {
        status: 'failed',
        error: error.message,
        hit: false
      };
    }
  }

  async checkOFACSanctions(address) {
    try {
      const response = await axios.get(
        `${this.sanctionsLists.ofac}/search`,
        {
          params: {
            address: address,
            format: 'json'
          },
          timeout: 5000
        }
      );

      return {
        list: 'OFAC',
        hit: response.data.results && response.data.results.length > 0,
        matches: response.data.results || []
      };
    } catch (error) {
      return {
        list: 'OFAC',
        hit: false,
        error: error.message
      };
    }
  }

  async checkEUSanctions(address) {
    if (!this.sanctionsLists.eu) {
      return { list: 'EU', hit: false, error: 'EU sanctions API not configured' };
    }

    try {
      const response = await axios.get(
        `${this.sanctionsLists.eu}/search`,
        {
          params: { address },
          timeout: 5000
        }
      );

      return {
        list: 'EU',
        hit: response.data.hit || false,
        matches: response.data.matches || []
      };
    } catch (error) {
      return {
        list: 'EU',
        hit: false,
        error: error.message
      };
    }
  }

  async checkUNSanctions(address) {
    if (!this.sanctionsLists.un) {
      return { list: 'UN', hit: false, error: 'UN sanctions API not configured' };
    }

    try {
      const response = await axios.get(
        `${this.sanctionsLists.un}/search`,
        {
          params: { address },
          timeout: 5000
        }
      );

      return {
        list: 'UN',
        hit: response.data.hit || false,
        matches: response.data.matches || []
      };
    } catch (error) {
      return {
        list: 'UN',
        hit: false,
        error: error.message
      };
    }
  }

  async checkRiskScore(address, amount) {
    try {
      let riskScore = 0;
      const factors = [];

      if (amount > 10000) {
        riskScore += 20;
        factors.push('High value transaction');
      }

      if (amount > 100000) {
        riskScore += 30;
        factors.push('Very high value transaction');
      }

      const addressPattern = /^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$/;
      if (!addressPattern.test(address)) {
        riskScore += 10;
        factors.push('Non-standard address format');
      }

      const riskLevel = riskScore >= 50 ? 'HIGH' : riskScore >= 25 ? 'MEDIUM' : 'LOW';

      return {
        status: 'completed',
        riskScore,
        riskLevel,
        factors
      };
    } catch (error) {
      return {
        status: 'failed',
        error: error.message,
        riskScore: 0,
        riskLevel: 'UNKNOWN'
      };
    }
  }

  calculateOverallRisk(checks) {
    let totalScore = 0;
    let maxScore = 0;
    const issues = [];

    if (checks.chainalysis?.status === 'completed') {
      const score = this.mapRiskLevelToScore(checks.chainalysis.riskLevel);
      totalScore += score;
      maxScore += 100;
      if (score > 50) issues.push('Chainalysis high risk');
    }

    if (checks.elliptic?.status === 'completed') {
      totalScore += checks.elliptic.riskScore || 0;
      maxScore += 100;
      if (checks.elliptic.riskScore > 50) issues.push('Elliptic high risk');
    }

    if (checks.sanctions?.hit) {
      totalScore += 100;
      maxScore += 100;
      issues.push('Sanctions list match');
    } else if (checks.sanctions?.status === 'completed') {
      maxScore += 100;
    }

    if (checks.riskScore?.status === 'completed') {
      totalScore += checks.riskScore.riskScore;
      maxScore += 100;
      if (checks.riskScore.riskScore > 50) issues.push('High transaction risk');
    }

    const overallScore = maxScore > 0 ? (totalScore / maxScore) * 100 : 0;
    const level = overallScore >= 70 ? 'HIGH' : overallScore >= 40 ? 'MEDIUM' : 'LOW';

    return {
      score: Math.round(overallScore),
      level,
      issues,
      recommendation: this.getRecommendation(level, issues)
    };
  }

  mapRiskLevelToScore(riskLevel) {
    switch (riskLevel?.toUpperCase()) {
      case 'HIGH': return 80;
      case 'MEDIUM': return 50;
      case 'LOW': return 20;
      default: return 30;
    }
  }

  mapEllipticRiskLevel(score) {
    if (score >= 70) return 'HIGH';
    if (score >= 40) return 'MEDIUM';
    return 'LOW';
  }

  getRecommendation(level, _issues) {
    switch (level) {
      case 'HIGH':
        return 'REJECT - High risk transaction, manual review required';
      case 'MEDIUM':
        return 'REVIEW - Medium risk, enhanced due diligence recommended';
      case 'LOW':
        return 'APPROVE - Low risk transaction';
      default:
        return 'REVIEW - Unable to determine risk level';
    }
  }

  extractResult(promiseResult) {
    if (promiseResult.status === 'fulfilled') {
      return promiseResult.value;
    } else {
      return {
        status: 'failed',
        error: promiseResult.reason?.message || 'Unknown error'
      };
    }
  }

  async recordComplianceCheck(results) {
    try {
      await ComplianceCheck.create({
        address: results.address,
        amount: results.amount,
        jurisdiction: results.jurisdiction,
        overallRisk: results.overallRisk.level,
        riskScore: results.overallRisk.score,
        approved: results.approved,
        checkResults: JSON.stringify(results.checks),
        createdAt: new Date()
      });
    } catch (error) {
      logger.error('Failed to record compliance check:', error);
    }
  }
}

module.exports = ComplianceService;
