const express = require('express');
const { cryptohostAuth, requireCryptohostAuth, requireCryptohostOperator } = require('../middleware/cryptohostAuth');
const logger = require('../utils/logger');

const router = express.Router();

router.get('/operator-status', requireCryptohostOperator, (req, res) => {
  res.json({ authenticated: true, user: req.user });
});

router.get('/auth-status', requireCryptohostAuth, async (req, res) => {
  try {
    res.json({
      authenticated: true,
      user: req.user,
      cryptohost_access: true,
      valid_tokens: cryptohostAuth.validTokens.length,
      timestamp: Math.floor(Date.now() / 1000)
    });
  } catch (error) {
    logger.error('Auth status check failed:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

router.get('/superadmin', requireCryptohostAuth, async (req, res) => {
  try {
    res.json({
      success: true,
      message: 'CryptoHost superadmin access granted',
      user: req.user,
      permissions: ['admin_access', 'system_control', 'vault_management'],
      cryptohost_version: '1.0.0'
    });
  } catch (error) {
    logger.error('Superadmin access failed:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

router.get('/system-status', requireCryptohostAuth, async (req, res) => {
  try {
    res.json({
      system: 'CryptoHost KoreNet Backend',
      status: 'operational',
      authenticated_user: req.user.email,
      vault_connections: 'active',
      compliance_status: 'compliant',
      security_level: 'maximum',
      version: '2.0.0'
    });
  } catch (error) {
    logger.error('System status check failed:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

router.post('/admin-action', requireCryptohostAuth, async (req, res) => {
  try {
    const { action } = req.body;
    
    if (!action) {
      return res.status(400).json({ error: 'Action parameter required' });
    }

    res.json({
      success: true,
      message: `Admin action '${action}' executed successfully`,
      user: req.user,
      action_timestamp: new Date().toISOString()
    });
  } catch (error) {
    logger.error('Admin action failed:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

router.post('/login', async (req, res) => {
  try {
    const { email, password } = req.body;
    
    if (!email || !password) {
      return res.status(400).json({ error: 'Email and password required' });
    }

    const user = await cryptohostAuth.getCurrentUser(req, email, password);
    
    res.json({
      success: true,
      message: 'Login successful',
      user: user,
      timestamp: new Date().toISOString()
    });
  } catch (error) {
    logger.error('Login failed:', error);
    res.status(401).json({ error: error.message });
  }
});

module.exports = router;
