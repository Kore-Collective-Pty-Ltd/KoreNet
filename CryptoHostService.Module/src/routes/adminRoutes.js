const express = require('express');
const router = express.Router();
const adminOrchestrator = require('../services/adminOrchestrator');
const logger = require('../utils/logger');

router.post('/koredoctor/diagnose', async (req, res) => {
  try {
    logger.info('Admin action: KoreDoctor diagnosis requested');
    const result = await adminOrchestrator.runKoreDoctorDiagnosis();
    
    res.json(result);
  } catch (error) {
    logger.error('Admin KoreDoctor diagnosis error:', error);
    res.status(500).json({
      success: false,
      error: 'Internal server error',
      message: error.message
    });
  }
});

router.post('/ledger-monitor/run', async (req, res) => {
  try {
    logger.info('Admin action: Ledger monitor trigger requested');
    const result = await adminOrchestrator.triggerLedgerMonitor();
    
    res.json(result);
  } catch (error) {
    logger.error('Admin ledger monitor error:', error);
    res.status(500).json({
      success: false,
      error: 'Internal server error',
      message: error.message
    });
  }
});

router.post('/lick/repair', async (req, res) => {
  try {
    logger.info('Admin action: LICK repair requested');
    const result = await adminOrchestrator.runLickRepair();
    
    res.json(result);
  } catch (error) {
    logger.error('Admin LICK repair error:', error);
    res.status(500).json({
      success: false,
      error: 'Internal server error',
      message: error.message
    });
  }
});

router.post('/autoheal/activate', async (req, res) => {
  try {
    logger.info('Admin action: Autoheal activation requested');
    const result = await adminOrchestrator.activateAutoheal();
    
    res.json(result);
  } catch (error) {
    logger.error('Admin autoheal activation error:', error);
    res.status(500).json({
      success: false,
      error: 'Internal server error',
      message: error.message
    });
  }
});

router.get('/status', async (req, res) => {
  try {
    const result = await adminOrchestrator.getAdminStatus();
    res.json(result);
  } catch (error) {
    logger.error('Admin status check error:', error);
    res.status(500).json({
      success: false,
      error: 'Internal server error',
      message: error.message
    });
  }
});

module.exports = router;
