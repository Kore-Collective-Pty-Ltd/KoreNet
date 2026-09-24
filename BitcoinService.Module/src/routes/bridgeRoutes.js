const express = require('express');
const Joi = require('joi');
const BridgeService = require('../services/bridgeService');
const { validateRequest } = require('../middleware/validation');

const router = express.Router();
const bridgeService = new BridgeService();

const swapSchema = Joi.object({
  fromAsset: Joi.string().valid('BTC', 'ETH', 'GOLD', 'USD').required(),
  toAsset: Joi.string().valid('BTC', 'ETH', 'GOLD', 'USD').required(),
  amount: Joi.number().positive().required(),
  fromAddress: Joi.string().required(),
  toAddress: Joi.string().required(),
  priority: Joi.string().valid('low', 'standard', 'high').default('standard')
});

const estimateSchema = Joi.object({
  fromAsset: Joi.string().valid('BTC', 'ETH', 'GOLD', 'USD').required(),
  toAsset: Joi.string().valid('BTC', 'ETH', 'GOLD', 'USD').required(),
  amount: Joi.number().positive().required()
});

router.get('/supported-pairs', async (req, res, next) => {
  try {
    const pairs = await bridgeService.getSupportedPairs();
    res.json(pairs);
  } catch (error) {
    next(error);
  }
});

router.get('/exchange-rate/:fromAsset/:toAsset', async (req, res, next) => {
  try {
    const { fromAsset, toAsset } = req.params;
    const rate = await bridgeService.getExchangeRate(fromAsset, toAsset);
    res.json(rate);
  } catch (error) {
    next(error);
  }
});

router.post('/estimate', validateRequest(estimateSchema), async (req, res, next) => {
  try {
    const { fromAsset, toAsset, amount } = req.body;
    const estimate = await bridgeService.estimateSwap(fromAsset, toAsset, amount);
    res.json(estimate);
  } catch (error) {
    next(error);
  }
});

router.post('/swap', validateRequest(swapSchema), async (req, res, next) => {
  try {
    const result = await bridgeService.executeSwap(req.body);
    res.json(result);
  } catch (error) {
    next(error);
  }
});

router.get('/swap/:swapId/status', async (req, res, next) => {
  try {
    const { swapId } = req.params;
    const status = await bridgeService.getSwapStatus(swapId);
    res.json(status);
  } catch (error) {
    next(error);
  }
});

module.exports = router;
