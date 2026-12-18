const express = require('express');
const Joi = require('joi');
const router = express.Router();

/**
 * SplitForwarder contract routes
 */

// Validation schemas
const addressSchema = Joi.string().pattern(/^0x[a-fA-F0-9]{40}$/).required();
const amountSchema = Joi.string().pattern(/^\d+(\.\d+)?$/).required();
const recipientSchema = Joi.object({
    address: addressSchema,
    bps: Joi.number().integer().min(1).max(10000).required(),
    name: Joi.string().min(1).max(100).required()
});

// Get split contract information
router.get('/info', async (req, res) => {
    try {
        const splitInfo = await req.splitService.getSplitInfo();
        res.json({
            success: true,
            data: splitInfo
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get split info',
            message: error.message
        });
    }
});

// Get all recipients
router.get('/recipients', async (req, res) => {
    try {
        const recipients = await req.splitService.getRecipients();
        res.json({
            success: true,
            data: recipients
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get recipients',
            message: error.message
        });
    }
});

// Get recipient statistics
router.get('/recipients/:address/stats', async (req, res) => {
    try {
        const { error } = addressSchema.validate(req.params.address);
        if (error) {
            return res.status(400).json({
                error: 'Invalid address format'
            });
        }

        const tokenAddress = req.query.token || null;
        const stats = await req.splitService.getRecipientStats(
            req.params.address,
            tokenAddress
        );
        
        res.json({
            success: true,
            data: stats
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get recipient stats',
            message: error.message
        });
    }
});

// Get total forwarded amounts
router.get('/total-forwarded', async (req, res) => {
    try {
        const tokenAddress = req.query.token || null;
        const totalForwarded = await req.splitService.getTotalForwarded(tokenAddress);
        
        res.json({
            success: true,
            data: totalForwarded
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get total forwarded',
            message: error.message
        });
    }
});

// Create ERC20 forward transaction data
router.post('/forward-erc20-data', async (req, res) => {
    try {
        const schema = Joi.object({
            tokenAddress: addressSchema,
            amount: amountSchema
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.splitService.createForwardERC20Data(
            value.tokenAddress,
            value.amount
        );
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create forward ERC20 data',
            message: error.message
        });
    }
});

// Create stored ERC20 forward transaction data
router.post('/forward-stored-erc20-data', async (req, res) => {
    try {
        const schema = Joi.object({
            tokenAddress: addressSchema
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.splitService.createForwardStoredERC20Data(
            value.tokenAddress
        );
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create forward stored ERC20 data',
            message: error.message
        });
    }
});

// Create ETH forward transaction data
router.post('/forward-eth-data', async (req, res) => {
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

        const transactionData = req.splitService.createForwardETHData(value.amount);
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create forward ETH data',
            message: error.message
        });
    }
});

// Create set recipients transaction data
router.post('/set-recipients-data', async (req, res) => {
    try {
        const schema = Joi.object({
            recipients: Joi.array().items(recipientSchema).min(1).max(10).required()
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        // Validate split configuration
        try {
            req.splitService.constructor.validateSplitConfig(value.recipients);
        } catch (validationError) {
            return res.status(400).json({
                error: 'Split configuration validation failed',
                message: validationError.message
            });
        }

        const transactionData = req.splitService.createSetRecipientsData(value.recipients);
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create set recipients data',
            message: error.message
        });
    }
});

// Create set recipient active transaction data
router.post('/set-recipient-active-data', async (req, res) => {
    try {
        const schema = Joi.object({
            index: Joi.number().integer().min(0).required(),
            active: Joi.boolean().required()
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.splitService.createSetRecipientActiveData(
            value.index,
            value.active
        );
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create set recipient active data',
            message: error.message
        });
    }
});

// Create set authorized forwarder transaction data
router.post('/set-authorized-forwarder-data', async (req, res) => {
    try {
        const schema = Joi.object({
            forwarder: addressSchema,
            authorized: Joi.boolean().required()
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.splitService.createSetAuthorizedForwarderData(
            value.forwarder,
            value.authorized
        );
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create set authorized forwarder data',
            message: error.message
        });
    }
});

// Create set forwarding fee transaction data
router.post('/set-forwarding-fee-data', async (req, res) => {
    try {
        const schema = Joi.object({
            fee: Joi.number().integer().min(0).max(1000).required(), // Max 10%
            feeRecipient: addressSchema
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.splitService.createSetForwardingFeeData(
            value.fee,
            value.feeRecipient
        );
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create set forwarding fee data',
            message: error.message
        });
    }
});

// Create set minimum forward amount transaction data
router.post('/set-min-forward-amount-data', async (req, res) => {
    try {
        const schema = Joi.object({
            minAmount: Joi.string().pattern(/^\d+$/).required()
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const transactionData = req.splitService.createSetMinForwardAmountData(
            value.minAmount
        );
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create set min forward amount data',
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

        const transactionData = req.splitService.createPauseData(value.pause);
        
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

// Create emergency withdraw transaction data
router.post('/emergency-withdraw-data', async (req, res) => {
    try {
        const schema = Joi.object({
            tokenAddress: Joi.string().pattern(/^0x[a-fA-F0-9]{40}$|^0x0$/).required(),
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

        // Convert '0x0' to zero address for ETH
        const tokenAddress = value.tokenAddress === '0x0' ? 
            '0x0000000000000000000000000000000000000000' : 
            value.tokenAddress;

        const transactionData = req.splitService.createEmergencyWithdrawData(
            tokenAddress,
            value.to,
            value.amount
        );
        
        res.json({
            success: true,
            data: transactionData
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to create emergency withdraw data',
            message: error.message
        });
    }
});

// Check if address is authorized forwarder
router.get('/authorized-forwarder/:address', async (req, res) => {
    try {
        const { error } = addressSchema.validate(req.params.address);
        if (error) {
            return res.status(400).json({
                error: 'Invalid address format'
            });
        }

        const status = await req.splitService.isAuthorizedForwarder(req.params.address);
        res.json({
            success: true,
            data: status
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to check authorized forwarder status',
            message: error.message
        });
    }
});

// Get payment forwarded events
router.get('/events/payment-forwarded', async (req, res) => {
    try {
        const fromBlock = req.query.fromBlock || 'latest';
        const toBlock = req.query.toBlock || 'latest';
        const limit = parseInt(req.query.limit) || 100;

        const events = await req.splitService.getPaymentForwardedEvents(fromBlock, toBlock, limit);
        res.json({
            success: true,
            data: events
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get payment forwarded events',
            message: error.message
        });
    }
});

// Get recipient paid events
router.get('/events/recipient-paid', async (req, res) => {
    try {
        const fromBlock = req.query.fromBlock || 'latest';
        const toBlock = req.query.toBlock || 'latest';
        const limit = parseInt(req.query.limit) || 100;

        const events = await req.splitService.getRecipientPaidEvents(fromBlock, toBlock, limit);
        res.json({
            success: true,
            data: events
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get recipient paid events',
            message: error.message
        });
    }
});

// Utility endpoints
router.post('/utils/validate-split', (req, res) => {
    try {
        const schema = Joi.object({
            recipients: Joi.array().items(recipientSchema).min(1).max(10).required()
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        // Validate split configuration
        const isValid = req.splitService.constructor.validateSplitConfig(value.recipients);
        
        const totalBPS = value.recipients.reduce((sum, r) => sum + Number(r.bps), 0);
        
        res.json({
            success: true,
            data: {
                valid: isValid,
                totalBPS,
                totalPercentage: req.splitService.constructor.bpsToPercentage(totalBPS),
                recipientCount: value.recipients.length
            }
        });
    } catch (error) {
        res.status(400).json({
            error: 'Split validation failed',
            message: error.message
        });
    }
});

router.post('/utils/bps-to-percentage', (req, res) => {
    try {
        const schema = Joi.object({
            bps: Joi.number().integer().min(0).max(10000).required()
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const percentage = req.splitService.constructor.bpsToPercentage(value.bps);
        res.json({
            success: true,
            data: {
                bps: value.bps,
                percentage
            }
        });
    } catch (error) {
        res.status(400).json({
            error: 'Failed to convert BPS to percentage',
            message: error.message
        });
    }
});

router.post('/utils/percentage-to-bps', (req, res) => {
    try {
        const schema = Joi.object({
            percentage: Joi.number().min(0).max(100).required()
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const bps = req.splitService.constructor.percentageToBps(value.percentage);
        res.json({
            success: true,
            data: {
                percentage: value.percentage,
                bps
            }
        });
    } catch (error) {
        res.status(400).json({
            error: 'Failed to convert percentage to BPS',
            message: error.message
        });
    }
});

module.exports = router;