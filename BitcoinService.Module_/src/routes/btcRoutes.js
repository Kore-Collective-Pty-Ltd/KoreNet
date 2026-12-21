const express = require('express');
const Joi = require('joi');
const BTCService = require('../services/btcService');
const ComplianceService = require('../services/complianceService');
const { validateRequest } = require('../middleware/validation');

const router = express.Router();
const btcService = new BTCService();
const complianceService = new ComplianceService();

const sendBitcoinSchema = Joi.object({
  fromAccount: Joi.string().required(),
  toAddress: Joi.string().pattern(/^[13][a-km-zA-HJ-NP-Z1-9]{25,34}$|^bc1[a-z0-9]{39,59}$/).required(),
  amountBTC: Joi.number().positive().max(150).required(),
  priority: Joi.string().valid('low', 'medium', 'high').default('medium'),
  skipCompliance: Joi.boolean().default(false)
});

const transactionStatusSchema = Joi.object({
  txid: Joi.string().required(),
  network: Joi.string().default('bitcoin')
});

router.get('/node/status', async (req, res, next) => {
  try {
    const status = await btcService.getNodeStatus();
    res.json(status);
  } catch (error) {
    next(error);
  }
});

router.post('/send', validateRequest(sendBitcoinSchema), async (req, res, next) => {
  try {
    const { toAddress, amountBTC, skipCompliance } = req.body;
    
    if (!skipCompliance) {
      const complianceCheck = await complianceService.performAMLCheck(
        toAddress, 
        amountBTC, 
        req.headers['x-jurisdiction'] || 'US'
      );
      
      if (!complianceCheck.approved) {
        return res.status(403).json({
          error: 'Transaction rejected by compliance check',
          complianceCheck: {
            riskLevel: complianceCheck.overallRisk.level,
            recommendation: complianceCheck.overallRisk.recommendation,
            issues: complianceCheck.overallRisk.issues
          }
        });
      }
    }
    
    const result = await btcService.sendBitcoin(req.body);
    res.json(result);
  } catch (error) {
    next(error);
  }
});

router.get('/transaction/:txid/status', validateRequest(transactionStatusSchema, 'params'), async (req, res, next) => {
  try {
    const { txid } = req.params;
    const { network } = req.query;
    
    const status = await btcService.getTransactionStatus(txid, network);
    res.json(status);
  } catch (error) {
    next(error);
  }
});

router.get('/fees', async (req, res, next) => {
  try {
    res.json({
      declared_fee_tiers: {
        low: { satPerByte: null, estimatedTime: '1-3 hours' },
        medium: { satPerByte: null, estimatedTime: '30-60 minutes' },
        high: { satPerByte: null, estimatedTime: '10-30 minutes' }
      },
      lastUpdated: new Date().toISOString(),
      evidence_basis: 'no estimatesmartfee call is made by this route, so every satPerByte is null. The estimatedTime strings are static build-time labels for the tier, not measured confirmation times'
    });
  } catch (error) {
    next(error);
  }
});

router.get('/balance/:address', async (req, res, next) => {
  try {
    const { address } = req.params;

    res.status(501).json({
      address,
      balance: null,
      unconfirmedBalance: null,
      evidence_basis: 'this route queries no Bitcoin node or indexer, so the balance is unknown. A zero is not returned because it is indistinguishable from a genuinely empty address'
    });
  } catch (error) {
    next(error);
  }
});

module.exports = router;
