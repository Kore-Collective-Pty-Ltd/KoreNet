const express = require('express');
const router = express.Router();

/**
 * Health check routes
 */

// Basic health check
router.get('/', (req, res) => {
    res.json({
        status: 'healthy',
        timestamp: new Date().toISOString(),
        service: 'KorePay Server',
        version: '7.7.7'
    });
});

// Detailed health check
router.get('/detailed', async (req, res) => {
    try {
        const health = {
            status: 'healthy',
            timestamp: new Date().toISOString(),
            service: 'KorePay Server',
            version: '7.7.7',
            uptime: process.uptime(),
            memory: process.memoryUsage(),
            environment: process.env.NODE_ENV || 'development',
            network: process.env.NETWORK || 'mainnet',
            checks: {
                database: 'not_implemented',
                blockchain: 'checking',
                safe: 'checking'
            }
        };

        // Add contract addresses if available
        if (process.env.GNOSIS_SAFE_ADDRESS) {
            health.contracts = {
                safe: process.env.GNOSIS_SAFE_ADDRESS,
                token: process.env.KORE_STABLE_ADDRESS,
                split: process.env.SPLIT_FORWARDER_ADDRESS
            };
        }

        res.json(health);
        
    } catch (error) {
        res.status(500).json({
            status: 'unhealthy',
            timestamp: new Date().toISOString(),
            error: error.message
        });
    }
});

// Readiness check (for Kubernetes)
router.get('/ready', (req, res) => {
    // Check if all required environment variables are set
    const requiredEnvVars = [
        'NETWORK',
        'RPC_URL',
        'PRIVATE_KEY'
    ];

    const missingVars = requiredEnvVars.filter(varName => !process.env[varName]);

    if (missingVars.length > 0) {
        return res.status(503).json({
            status: 'not_ready',
            missing_env_vars: missingVars,
            timestamp: new Date().toISOString()
        });
    }

    res.json({
        status: 'ready',
        timestamp: new Date().toISOString()
    });
});

// Liveness check (for Kubernetes)
router.get('/live', (req, res) => {
    res.json({
        status: 'alive',
        timestamp: new Date().toISOString(),
        pid: process.pid
    });
});

module.exports = router;