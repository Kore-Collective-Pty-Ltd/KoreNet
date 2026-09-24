const express = require('express');
const router = express.Router();
const logger = require('../utils/logger');
const {
  getCoreModulesStatus,
  getBlockchainStatus,
  getKoreIDMetrics,
  getVaultMetrics,
  getEscrowMetrics,
  getRouterMetrics,
  getOracleMetrics,
  getPulseMetrics,
  getGuardMetrics,
  getSettlementMetrics,
  getMeshMetrics,
  getUniversalServicesStatus
} = require('../services/dashboardAggregator');

router.get('/core-modules', async (req, res) => {
  try {
    logger.info('Fetching core modules status');
    const data = await getCoreModulesStatus();
    res.json(data);
  } catch (error) {
    logger.error(`Error fetching core modules: ${error.message}`);
    res.status(500).json({ error: 'Failed to fetch core modules status', message: error.message });
  }
});

router.get('/blockchains', async (req, res) => {
  try {
    logger.info('Fetching blockchain status');
    const data = await getBlockchainStatus();
    res.json(data);
  } catch (error) {
    logger.error(`Error fetching blockchains: ${error.message}`);
    res.status(500).json({ error: 'Failed to fetch blockchain status', message: error.message });
  }
});

router.get('/universal-services', async (req, res) => {
  try {
    logger.info('Fetching universal services status');
    const data = await getUniversalServicesStatus();
    res.json(data);
  } catch (error) {
    logger.error(`Error fetching universal services: ${error.message}`);
    res.status(500).json({ error: 'Failed to fetch universal services status', message: error.message });
  }
});

router.get('/koreid', async (req, res) => {
  try {
    logger.info('Fetching KoreID metrics');
    const data = await getKoreIDMetrics();
    res.json(data);
  } catch (error) {
    logger.error(`Error fetching KoreID metrics: ${error.message}`);
    res.status(500).json({ error: 'Failed to fetch KoreID metrics', message: error.message });
  }
});

router.get('/vault', async (req, res) => {
  try {
    logger.info('Fetching vault metrics');
    const data = await getVaultMetrics();
    res.json(data);
  } catch (error) {
    logger.error(`Error fetching vault metrics: ${error.message}`);
    res.status(500).json({ error: 'Failed to fetch vault metrics', message: error.message });
  }
});

router.get('/escrow', async (req, res) => {
  try {
    logger.info('Fetching escrow metrics');
    const data = await getEscrowMetrics();
    res.json(data);
  } catch (error) {
    logger.error(`Error fetching escrow metrics: ${error.message}`);
    res.status(500).json({ error: 'Failed to fetch escrow metrics', message: error.message });
  }
});

router.get('/router', async (req, res) => {
  try {
    logger.info('Fetching router metrics');
    const data = await getRouterMetrics();
    res.json(data);
  } catch (error) {
    logger.error(`Error fetching router metrics: ${error.message}`);
    res.status(500).json({ error: 'Failed to fetch router metrics', message: error.message });
  }
});

router.get('/oracle', async (req, res) => {
  try {
    logger.info('Fetching oracle metrics');
    const data = await getOracleMetrics();
    res.json(data);
  } catch (error) {
    logger.error(`Error fetching oracle metrics: ${error.message}`);
    res.status(500).json({ error: 'Failed to fetch oracle metrics', message: error.message });
  }
});

router.get('/pulse', async (req, res) => {
  try {
    logger.info('Fetching pulse metrics');
    const data = await getPulseMetrics();
    res.json(data);
  } catch (error) {
    logger.error(`Error fetching pulse metrics: ${error.message}`);
    res.status(500).json({ error: 'Failed to fetch pulse metrics', message: error.message });
  }
});

router.get('/guard', async (req, res) => {
  try {
    logger.info('Fetching guard metrics');
    const data = await getGuardMetrics();
    res.json(data);
  } catch (error) {
    logger.error(`Error fetching guard metrics: ${error.message}`);
    res.status(500).json({ error: 'Failed to fetch guard metrics', message: error.message });
  }
});

router.get('/settlement', async (req, res) => {
  try {
    logger.info('Fetching settlement metrics');
    const data = await getSettlementMetrics();
    res.json(data);
  } catch (error) {
    logger.error(`Error fetching settlement metrics: ${error.message}`);
    res.status(500).json({ error: 'Failed to fetch settlement metrics', message: error.message });
  }
});

router.get('/mesh', async (req, res) => {
  try {
    logger.info('Fetching mesh metrics');
    const data = await getMeshMetrics();
    res.json(data);
  } catch (error) {
    logger.error(`Error fetching mesh metrics: ${error.message}`);
    res.status(500).json({ error: 'Failed to fetch mesh metrics', message: error.message });
  }
});

router.get('/all', async (req, res) => {
  try {
    logger.info('Fetching all dashboard data');
    const [coreModules, blockchains, universalServices] = await Promise.all([
      getCoreModulesStatus(),
      getBlockchainStatus(),
      getUniversalServicesStatus()
    ]);

    res.json({
      coreModules,
      blockchains,
      universalServices,
      timestamp: new Date().toISOString()
    });
  } catch (error) {
    logger.error(`Error fetching all dashboard data: ${error.message}`);
    res.status(500).json({ error: 'Failed to fetch dashboard data', message: error.message });
  }
});

module.exports = router;
