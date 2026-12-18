const express = require('express');
const Joi = require('joi');
const router = express.Router();

/**
 * KoreStable token routes
 */

// Validation schemas
const addressSchema = Joi.string().pattern(/^0x[a-fA-F0-9]{40}$/).required();
const amountSchema = Joi.string().pattern(/^\d+(\.\d+)?$/).required();
const roleSchema = Joi.string().valid('MINTER_ROLE', 'PAUSER_ROLE', 'DEFAULT_ADMIN_ROLE').required();

// Get token information
router.get('/info', async (req, res) => {
    try {
        const tokenInfo = await req.tokenService.getTokenInfo();
        res.json({
            success: true,
            data: tokenInfo
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get token info',
            message: error.message
        });
    }
});

// Get account balance
router.get('/balance/:address', async (req, res) => {
    try {
        const { error } = addressSchema.validate(req.params.address);
        if (error) {
            return res.status(400).json({
                error: 'Invalid address format'
            });
        }

        const balance = await req.tokenService.getBalance(req.params.address);
        res.json({
            success: true,
            data: balance
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get balance',
            message: error.message
        });
    }
});

// Get multiple balances
router.post('/balances', async (req, res) => {
    try {
        const schema = Joi.object({
            addresses: Joi.array().items(addressSchema).min(1).max(100).required()
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const balances = await req.tokenService.getBalances(value.addresses);
        res.json({
            success: true,
            data: balances
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get balances',
            message: error.message
        });
    }
});

// Get allowance
router.get('/allowance/:owner/:spender', async (req, res) => {
    try {
        const ownerValidation = addressSchema.validate(req.params.owner);
        const spenderValidation = addressSchema.validate(req.params.spender);
        
        if (ownerValidation.error || spenderValidation.error) {
            return res.status(400).json({
                error: 'Invalid address format'
            });
        }

        const allowance = await req.tokenService.getAllowance(
            req.params.owner,
            req.params.spender
        );
        
        res.json({
            success: true,
            data: allowance
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get allowance',
            message: error.message
        });
    }
});

// Create transfer transaction data
router.post('/transfer-data', async (req, res) => {
    try {
        const schema = Joi.object({
            to: addressSchema,
            amount: amountSchema
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.tokenService.createTransferData(
            value.to,
            value.amount
        );
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create transfer data',
            message: error.message
        });
    }
});

// Create mint transaction data
router.post('/mint-data', async (req, res) => {
    try {
        const schema = Joi.object({
            to: addressSchema,
            amount: amountSchema
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.tokenService.createMintData(
            value.to,
            value.amount
        );
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create mint data',
            message: error.message
        });
    }
});

// Create burn transaction data
router.post('/burn-data', async (req, res) => {
    try {
        const schema = Joi.object({
            amount: amountSchema
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.tokenService.createBurnData(value.amount);
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create burn data',
            message: error.message
        });
    }
});

// Create approve transaction data
router.post('/approve-data', async (req, res) => {
    try {
        const schema = Joi.object({
            spender: addressSchema,
            amount: amountSchema
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.tokenService.createApproveData(
            value.spender,
            value.amount
        );
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create approve data',
            message: error.message
        });
    }
});

// Create blacklist transaction data
router.post('/blacklist-data', async (req, res) => {
    try {
        const schema = Joi.object({
            account: addressSchema,
            blacklist: Joi.boolean().default(true)
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.tokenService.createBlacklistData(
            value.account,
            value.blacklist
        );
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create blacklist data',
            message: error.message
        });
    }
});

// Create pause transaction data
router.post('/pause-data', async (req, res) => {
    try {
        const schema = Joi.object({
            pause: Joi.boolean().default(true)
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.tokenService.createPauseData(value.pause);
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create pause data',
            message: error.message
        });
    }
});

// Check blacklist status
router.get('/blacklisted/:address', async (req, res) => {
    try {
        const { error } = addressSchema.validate(req.params.address);
        if (error) {
            return res.status(400).json({
                error: 'Invalid address format'
            });
        }

        const status = await req.tokenService.isBlacklisted(req.params.address);
        res.json({
            success: true,
            data: status
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to check blacklist status',
            message: error.message
        });
    }
});

// Get daily mint amount
router.get('/daily-mint/:address', async (req, res) => {
    try {
        const { error } = addressSchema.validate(req.params.address);
        if (error) {
            return res.status(400).json({
                error: 'Invalid address format'
            });
        }

        const dailyMint = await req.tokenService.getDailyMintAmount(req.params.address);
        res.json({
            success: true,
            data: dailyMint
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get daily mint amount',
            message: error.message
        });
    }
});

// Check role
router.get('/role/:role/:address', async (req, res) => {
    try {
        const roleValidation = roleSchema.validate(req.params.role);
        const addressValidation = addressSchema.validate(req.params.address);
        
        if (roleValidation.error || addressValidation.error) {
            return res.status(400).json({
                error: 'Invalid role or address format'
            });
        }

        const roleStatus = await req.tokenService.hasRole(
            req.params.role,
            req.params.address
        );
        
        res.json({
            success: true,
            data: roleStatus
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to check role',
            message: error.message
        });
    }
});

// Create grant role transaction data
router.post('/grant-role-data', async (req, res) => {
    try {
        const schema = Joi.object({
            role: roleSchema,
            account: addressSchema
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.tokenService.createGrantRoleData(
            value.role,
            value.account
        );
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create grant role data',
            message: error.message
        });
    }
});

// Create revoke role transaction data
router.post('/revoke-role-data', async (req, res) => {
    try {
        const schema = Joi.object({
            role: roleSchema,
            account: addressSchema
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.tokenService.createRevokeRoleData(
            value.role,
            value.account
        );
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create revoke role data',
            message: error.message
        });
    }
});

// Get transfer events
router.get('/events/transfers', async (req, res) => {
    try {
        const fromBlock = req.query.fromBlock || 'latest';
        const toBlock = req.query.toBlock || 'latest';
        const limit = parseInt(req.query.limit) || 100;

        const events = await req.tokenService.getTransferEvents(fromBlock, toBlock, limit);
        res.json({
            success: true,
            data: events
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get transfer events',
            message: error.message
        });
    }
});

// Get mint events
router.get('/events/mints', async (req, res) => {
    try {
        const fromBlock = req.query.fromBlock || 'latest';
        const toBlock = req.query.toBlock || 'latest';
        const limit = parseInt(req.query.limit) || 100;

        const events = await req.tokenService.getMintEvents(fromBlock, toBlock, limit);
        res.json({
            success: true,
            data: events
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get mint events',
            message: error.message
        });
    }
});

// Utility endpoints
router.get('/utils/validate-address/:address', (req, res) => {
    const isValid = req.tokenService.constructor.isValidAddress(req.params.address);
    res.json({
        success: true,
        data: {
            address: req.params.address,
            valid: isValid
        }
    });
});

router.post('/utils/format-amount', (req, res) => {
    try {
        const schema = Joi.object({
            amount: Joi.string().required(),
            decimals: Joi.number().integer().min(0).max(18).default(6)
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const formatted = req.tokenService.constructor.formatAmount(value.amount, value.decimals);
        res.json({
            success: true,
            data: {
                original: value.amount,
                formatted,
                decimals: value.decimals
            }
        });
    } catch (error) {
        res.status(400).json({
            error: 'Failed to format amount',
            message: error.message
        });
    }
});

router.post('/utils/parse-amount', (req, res) => {
    try {
        const schema = Joi.object({
            amount: Joi.string().required(),
            decimals: Joi.number().integer().min(0).max(18).default(6)
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const parsed = req.tokenService.constructor.parseAmount(value.amount, value.decimals);
        res.json({
            success: true,
            data: {
                original: value.amount,
                parsed: parsed.toString(),
                decimals: value.decimals
            }
        });
    } catch (error) {
        res.status(400).json({
            error: 'Failed to parse amount',
            message: error.message
        });
    }
});

module.exports = router;