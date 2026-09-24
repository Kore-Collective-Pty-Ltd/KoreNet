const express = require('express');
const Joi = require('joi');
const router = express.Router();

/**
 * Gnosis Safe multisig routes
 */

// Validation schemas
const addressSchema = Joi.string().pattern(/^0x[a-fA-F0-9]{40}$/).required();
const transactionSchema = Joi.object({
    to: addressSchema,
    value: Joi.string().pattern(/^\d+$/).default('0'),
    data: Joi.string().pattern(/^0x[a-fA-F0-9]*$/).default('0x'),
    operation: Joi.number().integer().min(0).max(1).default(0)
});

const safeTxHashSchema = Joi.string().pattern(/^0x[a-fA-F0-9]{64}$/).required();

// Middleware to validate request body
const validate = (schema) => (req, res, next) => {
    const { error, value } = schema.validate(req.body);
    if (error) {
        return res.status(400).json({
            error: 'Validation error',
            details: error.details.map(d => d.message)
        });
    }
    req.body = value;
    next();
};

// Get Safe information
router.get('/info', async (req, res) => {
    try {
        const safeInfo = await req.safeService.getSafeInfo();
        res.json({
            success: true,
            data: safeInfo
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get Safe info',
            message: error.message
        });
    }
});

// Propose a transaction
router.post('/propose', validate(transactionSchema), async (req, res) => {
    try {
        const { to, value, data, operation } = req.body;
        
        const result = await req.safeService.proposeTransaction(
            to,
            BigInt(value),
            data,
            operation
        );
        
        res.json({
            success: true,
            data: result
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to propose transaction',
            message: error.message
        });
    }
});

// Execute a transaction
router.post('/execute/:safeTxHash', async (req, res) => {
    try {
        const { error } = safeTxHashSchema.validate(req.params.safeTxHash);
        if (error) {
            return res.status(400).json({
                error: 'Invalid Safe transaction hash'
            });
        }

        const result = await req.safeService.executeTransaction(req.params.safeTxHash);
        
        res.json({
            success: true,
            data: result
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to execute transaction',
            message: error.message
        });
    }
});

// Confirm/sign a transaction
router.post('/confirm/:safeTxHash', async (req, res) => {
    try {
        const { error } = safeTxHashSchema.validate(req.params.safeTxHash);
        if (error) {
            return res.status(400).json({
                error: 'Invalid Safe transaction hash'
            });
        }

        const result = await req.safeService.confirmTransaction(req.params.safeTxHash);
        
        res.json({
            success: true,
            data: result
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to confirm transaction',
            message: error.message
        });
    }
});

// Get pending transactions
router.get('/pending', async (req, res) => {
    try {
        const result = await req.safeService.getPendingTransactions();
        
        res.json({
            success: true,
            data: result
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get pending transactions',
            message: error.message
        });
    }
});

// Get transaction history
router.get('/history', async (req, res) => {
    try {
        const limit = parseInt(req.query.limit) || 20;
        const result = await req.safeService.getTransactionHistory(limit);
        
        res.json({
            success: true,
            data: result
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to get transaction history',
            message: error.message
        });
    }
});

// Propose token transfer
router.post('/transfer-token', async (req, res) => {
    try {
        const schema = Joi.object({
            tokenAddress: addressSchema,
            to: addressSchema,
            amount: Joi.string().pattern(/^\d+$/).required()
        });

        const { error, value } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const { tokenAddress, to, amount } = value;
        
        const result = await req.safeService.proposeTokenTransfer(
            tokenAddress,
            to,
            BigInt(amount)
        );
        
        res.json({
            success: true,
            data: result
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to propose token transfer',
            message: error.message
        });
    }
});

// Propose contract call
router.post('/contract-call', async (req, res) => {
    try {
        const schema = Joi.object({
            contractAddress: addressSchema,
            functionName: Joi.string().required(),
            args: Joi.array().required(),
            abi: Joi.array().required(),
            value: Joi.string().pattern(/^\d+$/).default('0')
        });

        const { error, value: validatedData } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const { contractAddress, functionName, args, abi, value } = validatedData;
        
        const result = await req.safeService.proposeContractCall(
            contractAddress,
            functionName,
            args,
            abi,
            BigInt(value)
        );
        
        res.json({
            success: true,
            data: result
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to propose contract call',
            message: error.message
        });
    }
});

// Batch transactions endpoint
router.post('/batch', async (req, res) => {
    try {
        const schema = Joi.object({
            transactions: Joi.array().items(transactionSchema).min(1).max(10).required()
        });

        const { error, value: batchData } = schema.validate(req.body);
        if (error) {
            return res.status(400).json({
                error: 'Validation error',
                details: error.details.map(d => d.message)
            });
        }

        const results = [];
        
        // Process transactions sequentially to maintain order
        for (const tx of batchData.transactions) {
            try {
                const result = await req.safeService.proposeTransaction(
                    tx.to,
                    BigInt(tx.value),
                    tx.data,
                    tx.operation
                );
                results.push({
                    success: true,
                    transaction: tx,
                    result
                });
            } catch (error) {
                results.push({
                    success: false,
                    transaction: tx,
                    error: error.message
                });
            }
        }
        
        res.json({
            success: true,
            data: {
                processed: results.length,
                successful: results.filter(r => r.success).length,
                failed: results.filter(r => !r.success).length,
                results
            }
        });
    } catch (error) {
        res.status(500).json({
            error: 'Failed to process batch transactions',
            message: error.message
        });
    }
});

module.exports = router;