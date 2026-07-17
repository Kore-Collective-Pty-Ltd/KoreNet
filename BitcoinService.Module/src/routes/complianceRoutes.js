const express = require('express');
const Joi = require('joi');
const ComplianceService = require('../services/complianceService');
const { validateRequest } = require('../middleware/validation');

const router = express.Router();
const complianceService = new ComplianceService();

const amlCheckSchema = Joi.object({
  address: Joi.string().required(),
  amount: Joi.number().positive().required(),
  jurisdiction: Joi.string().default('US')
});

router.post('/aml-check', validateRequest(amlCheckSchema), async (req, res, next) => {
  try {
    const { address, amount, jurisdiction } = req.body;
    const result = await complianceService.performAMLCheck(address, amount, jurisdiction);
    res.json(result);
  } catch (error) {
    next(error);
  }
});

router.get('/sanctions/:address', async (req, res, next) => {
  try {
    const { address } = req.params;
    const jurisdiction = req.query.jurisdiction || 'GLOBAL';
    
    const result = await complianceService.checkSanctionsList(address, jurisdiction);
    res.json(result);
  } catch (error) {
    next(error);
  }
});

router.get('/risk-score/:address', async (req, res, next) => {
  try {
    const { address } = req.params;
    const amount = parseFloat(req.query.amount) || 0;
    
    const result = await complianceService.checkRiskScore(address, amount);
    res.json(result);
  } catch (error) {
    next(error);
  }
});

router.get('/jurisdictions', async (req, res, next) => {
  try {
    const jurisdictions = [
      { code: 'US', name: 'United States', sanctions: ['OFAC'] },
      { code: 'EU', name: 'European Union', sanctions: ['EU'] },
      { code: 'UK', name: 'United Kingdom', sanctions: ['HMT'] },
      { code: 'GLOBAL', name: 'Global', sanctions: ['OFAC', 'EU', 'UN'] }
    ];
    
    res.json({ jurisdictions });
  } catch (error) {
    next(error);
  }
});

module.exports = router;
