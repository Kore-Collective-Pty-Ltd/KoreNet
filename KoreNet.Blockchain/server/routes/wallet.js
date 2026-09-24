const express = require('express');
const rateLimit = require('express-rate-limit');
const { body, param, query, validationResult } = require('express-validator');
const WalletService = require('../services/WalletService');
const SafeService = require('../services/SafeService');

const router = express.Router();

// Rate limiting for wallet operations
const walletLimiter = rateLimit({
    windowMs: 15 * 60 * 1000, // 15 minutes
    max: 100, // limit each IP to 100 requests per windowMs
    message: 'Too many wallet requests, try again later'
});

// Rate limiting for minting operations (more restrictive)
const mintingLimiter = rateLimit({
    windowMs: 60 * 60 * 1000, // 1 hour
    max: 50, // limit each IP to 50 minting requests per hour
    message: 'Too many minting requests, try again later'
});

// Validation middleware
const validateRequest = (req, res, next) => {
    const errors = validationResult(req);
    if (!errors.isEmpty()) {
        return res.status(400).json({
            success: false,
            error: 'Validation error',
            details: errors.array()
        });
    }
    next();
};

/**
 * @route GET /api/wallet/info
 * @desc Get master wallet contract information
 * @access Public
 */
router.get('/info', walletLimiter, async (req, res) => {
    try {
        const walletService = new WalletService(req.app.locals.config);
        const info = await walletService.getWalletContractInfo();
        
        res.json({
            success: true,
            data: info
        });
    } catch (error) {
        console.error('Error getting wallet info:', error);
        res.status(500).json({
            success: false,
            error: error.message
        });
    }
});

/**
 * @route POST /api/wallet/create
 * @desc Create a new wallet through Gnosis Safe
 * @access Private
 */
router.post('/create',
    walletLimiter,
    [
        body('walletType')
            .isString()
            .isLength({ min: 1, max: 50 })
            .withMessage('Wallet type must be 1-50 characters'),
        body('safeAddress')
            .isEthereumAddress()
            .withMessage('Invalid safe address'),
        body('description')
            .optional()
            .isString()
            .isLength({ max: 200 })
            .withMessage('Description must be max 200 characters')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { walletType, safeAddress, description } = req.body;
            
            const walletService = new WalletService(req.app.locals.config);
            const safeService = new SafeService(req.app.locals.config);
            
            // Create transaction data for wallet creation
            const transactionData = walletService.createWalletData(walletType);
            
            // Propose transaction to Gnosis Safe
            const result = await safeService.proposeTransaction(
                safeAddress,
                transactionData.to,
                transactionData.value,
                transactionData.data,
                description || transactionData.description
            );
            
            res.json({
                success: true,
                data: {
                    safeTransactionHash: result.safeTransactionHash,
                    transactionData,
                    walletType,
                    message: 'Wallet creation transaction proposed successfully'
                }
            });
        } catch (error) {
            console.error('Error creating wallet:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route GET /api/wallet/:address/info
 * @desc Get wallet information
 * @access Public
 */
router.get('/:address/info',
    walletLimiter,
    [
        param('address')
            .isEthereumAddress()
            .withMessage('Invalid wallet address')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { address } = req.params;
            
            const walletService = new WalletService(req.app.locals.config);
            const walletInfo = await walletService.getWalletInfo(address);
            
            res.json({
                success: true,
                data: walletInfo
            });
        } catch (error) {
            console.error('Error getting wallet info:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route GET /api/wallet/:address/tokens
 * @desc Get wallet tokens with pagination
 * @access Public
 */
router.get('/:address/tokens',
    walletLimiter,
    [
        param('address')
            .isEthereumAddress()
            .withMessage('Invalid wallet address'),
        query('offset')
            .optional()
            .isInt({ min: 0 })
            .withMessage('Offset must be non-negative integer'),
        query('limit')
            .optional()
            .isInt({ min: 1, max: 1000 })
            .withMessage('Limit must be between 1 and 1000')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { address } = req.params;
            const offset = parseInt(req.query.offset) || 0;
            const limit = parseInt(req.query.limit) || 100;
            
            const walletService = new WalletService(req.app.locals.config);
            const tokens = await walletService.getWalletTokens(address, offset, limit);
            
            res.json({
                success: true,
                data: tokens
            });
        } catch (error) {
            console.error('Error getting wallet tokens:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route POST /api/wallet/mint
 * @desc Mint metadata token through Gnosis Safe
 * @access Private
 */
router.post('/mint',
    mintingLimiter,
    [
        body('to')
            .isEthereumAddress()
            .withMessage('Invalid recipient address'),
        body('metadataJson')
            .isString()
            .isLength({ min: 1, max: 10000 })
            .withMessage('Metadata JSON must be 1-10000 characters'),
        body('safeAddress')
            .isEthereumAddress()
            .withMessage('Invalid safe address'),
        body('mintingFee')
            .optional()
            .isNumeric()
            .withMessage('Invalid minting fee'),
        body('description')
            .optional()
            .isString()
            .isLength({ max: 200 })
            .withMessage('Description must be max 200 characters')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { to, metadataJson, safeAddress, mintingFee, description } = req.body;
            
            // Validate metadata JSON
            const validation = WalletService.validateMetadata(metadataJson);
            if (!validation.valid) {
                return res.status(400).json({
                    success: false,
                    error: 'Invalid metadata JSON',
                    details: validation.error
                });
            }
            
            const walletService = new WalletService(req.app.locals.config);
            const safeService = new SafeService(req.app.locals.config);
            
            // Create transaction data for token minting
            const transactionData = walletService.createMintTokenData(to, metadataJson, mintingFee);
            
            // Propose transaction to Gnosis Safe
            const result = await safeService.proposeTransaction(
                safeAddress,
                transactionData.to,
                transactionData.value,
                transactionData.data,
                description || transactionData.description
            );
            
            res.json({
                success: true,
                data: {
                    safeTransactionHash: result.safeTransactionHash,
                    transactionData,
                    recipient: to,
                    metadataSize: validation.size,
                    message: 'Token minting transaction proposed successfully'
                }
            });
        } catch (error) {
            console.error('Error minting token:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route POST /api/wallet/batch-mint
 * @desc Batch mint metadata tokens through Gnosis Safe
 * @access Private
 */
router.post('/batch-mint',
    mintingLimiter,
    [
        body('to')
            .isEthereumAddress()
            .withMessage('Invalid recipient address'),
        body('metadataJsonArray')
            .isArray({ min: 1, max: 1000 })
            .withMessage('Metadata array must contain 1-1000 items'),
        body('metadataJsonArray.*')
            .isString()
            .isLength({ min: 1, max: 10000 })
            .withMessage('Each metadata JSON must be 1-10000 characters'),
        body('safeAddress')
            .isEthereumAddress()
            .withMessage('Invalid safe address'),
        body('mintingFee')
            .optional()
            .isNumeric()
            .withMessage('Invalid minting fee'),
        body('description')
            .optional()
            .isString()
            .isLength({ max: 200 })
            .withMessage('Description must be max 200 characters')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { to, metadataJsonArray, safeAddress, mintingFee, description } = req.body;
            
            // Validate each metadata JSON
            const validationResults = metadataJsonArray.map((json, index) => ({
                index,
                ...WalletService.validateMetadata(json)
            }));
            
            const invalidItems = validationResults.filter(result => !result.valid);
            if (invalidItems.length > 0) {
                return res.status(400).json({
                    success: false,
                    error: 'Invalid metadata JSON items',
                    details: invalidItems
                });
            }
            
            const totalSize = validationResults.reduce((sum, result) => sum + result.size, 0);
            
            const walletService = new WalletService(req.app.locals.config);
            const safeService = new SafeService(req.app.locals.config);
            
            // Create transaction data for batch minting
            const transactionData = walletService.createBatchMintData(to, metadataJsonArray, mintingFee);
            
            // Propose transaction to Gnosis Safe
            const result = await safeService.proposeTransaction(
                safeAddress,
                transactionData.to,
                transactionData.value,
                transactionData.data,
                description || transactionData.description
            );
            
            res.json({
                success: true,
                data: {
                    safeTransactionHash: result.safeTransactionHash,
                    transactionData,
                    recipient: to,
                    tokenCount: metadataJsonArray.length,
                    totalMetadataSize: totalSize,
                    message: 'Batch minting transaction proposed successfully'
                }
            });
        } catch (error) {
            console.error('Error batch minting tokens:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route GET /api/wallet/token/:tokenId
 * @desc Get token metadata
 * @access Public
 */
router.get('/token/:tokenId',
    walletLimiter,
    [
        param('tokenId')
            .isNumeric()
            .withMessage('Invalid token ID')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { tokenId } = req.params;
            
            const walletService = new WalletService(req.app.locals.config);
            const tokenData = await walletService.getTokenMetadata(tokenId);
            
            res.json({
                success: true,
                data: tokenData
            });
        } catch (error) {
            console.error('Error getting token metadata:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route POST /api/wallet/tokens/batch
 * @desc Get multiple token metadata
 * @access Public
 */
router.post('/tokens/batch',
    walletLimiter,
    [
        body('tokenIds')
            .isArray({ min: 1, max: 100 })
            .withMessage('Token IDs array must contain 1-100 items'),
        body('tokenIds.*')
            .isNumeric()
            .withMessage('Each token ID must be numeric')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { tokenIds } = req.body;
            
            const walletService = new WalletService(req.app.locals.config);
            const tokensData = await walletService.getMultipleTokenMetadata(tokenIds);
            
            res.json({
                success: true,
                data: tokensData
            });
        } catch (error) {
            console.error('Error getting multiple token metadata:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route POST /api/wallet/:address/deactivate
 * @desc Deactivate wallet through Gnosis Safe
 * @access Private
 */
router.post('/:address/deactivate',
    walletLimiter,
    [
        param('address')
            .isEthereumAddress()
            .withMessage('Invalid wallet address'),
        body('safeAddress')
            .isEthereumAddress()
            .withMessage('Invalid safe address'),
        body('description')
            .optional()
            .isString()
            .isLength({ max: 200 })
            .withMessage('Description must be max 200 characters')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { address } = req.params;
            const { safeAddress, description } = req.body;
            
            const walletService = new WalletService(req.app.locals.config);
            const safeService = new SafeService(req.app.locals.config);
            
            // Create transaction data for wallet deactivation
            const transactionData = walletService.createDeactivateWalletData(address);
            
            // Propose transaction to Gnosis Safe
            const result = await safeService.proposeTransaction(
                safeAddress,
                transactionData.to,
                transactionData.value,
                transactionData.data,
                description || transactionData.description
            );
            
            res.json({
                success: true,
                data: {
                    safeTransactionHash: result.safeTransactionHash,
                    transactionData,
                    walletAddress: address,
                    message: 'Wallet deactivation transaction proposed successfully'
                }
            });
        } catch (error) {
            console.error('Error deactivating wallet:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route POST /api/wallet/:address/reactivate
 * @desc Reactivate wallet through Gnosis Safe
 * @access Private
 */
router.post('/:address/reactivate',
    walletLimiter,
    [
        param('address')
            .isEthereumAddress()
            .withMessage('Invalid wallet address'),
        body('safeAddress')
            .isEthereumAddress()
            .withMessage('Invalid safe address'),
        body('description')
            .optional()
            .isString()
            .isLength({ max: 200 })
            .withMessage('Description must be max 200 characters')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { address } = req.params;
            const { safeAddress, description } = req.body;
            
            const walletService = new WalletService(req.app.locals.config);
            const safeService = new SafeService(req.app.locals.config);
            
            // Create transaction data for wallet reactivation
            const transactionData = walletService.createReactivateWalletData(address);
            
            // Propose transaction to Gnosis Safe
            const result = await safeService.proposeTransaction(
                safeAddress,
                transactionData.to,
                transactionData.value,
                transactionData.data,
                description || transactionData.description
            );
            
            res.json({
                success: true,
                data: {
                    safeTransactionHash: result.safeTransactionHash,
                    transactionData,
                    walletAddress: address,
                    message: 'Wallet reactivation transaction proposed successfully'
                }
            });
        } catch (error) {
            console.error('Error reactivating wallet:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route POST /api/wallet/admin/set-minter
 * @desc Set authorized minter through Gnosis Safe
 * @access Admin
 */
router.post('/admin/set-minter',
    walletLimiter,
    [
        body('minter')
            .isEthereumAddress()
            .withMessage('Invalid minter address'),
        body('authorized')
            .isBoolean()
            .withMessage('Authorized must be boolean'),
        body('safeAddress')
            .isEthereumAddress()
            .withMessage('Invalid safe address'),
        body('description')
            .optional()
            .isString()
            .isLength({ max: 200 })
            .withMessage('Description must be max 200 characters')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { minter, authorized, safeAddress, description } = req.body;
            
            const walletService = new WalletService(req.app.locals.config);
            const safeService = new SafeService(req.app.locals.config);
            
            // Create transaction data for setting authorized minter
            const transactionData = walletService.createSetAuthorizedMinterData(minter, authorized);
            
            // Propose transaction to Gnosis Safe
            const result = await safeService.proposeTransaction(
                safeAddress,
                transactionData.to,
                transactionData.value,
                transactionData.data,
                description || transactionData.description
            );
            
            res.json({
                success: true,
                data: {
                    safeTransactionHash: result.safeTransactionHash,
                    transactionData,
                    minter,
                    authorized,
                    message: 'Set minter authorization transaction proposed successfully'
                }
            });
        } catch (error) {
            console.error('Error setting authorized minter:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route POST /api/wallet/admin/set-fee
 * @desc Set minting fee through Gnosis Safe
 * @access Admin
 */
router.post('/admin/set-fee',
    walletLimiter,
    [
        body('fee')
            .isNumeric()
            .withMessage('Invalid fee amount'),
        body('feeRecipient')
            .isEthereumAddress()
            .withMessage('Invalid fee recipient address'),
        body('safeAddress')
            .isEthereumAddress()
            .withMessage('Invalid safe address'),
        body('description')
            .optional()
            .isString()
            .isLength({ max: 200 })
            .withMessage('Description must be max 200 characters')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { fee, feeRecipient, safeAddress, description } = req.body;
            
            const walletService = new WalletService(req.app.locals.config);
            const safeService = new SafeService(req.app.locals.config);
            
            // Create transaction data for setting minting fee
            const transactionData = walletService.createSetMintingFeeData(fee, feeRecipient);
            
            // Propose transaction to Gnosis Safe
            const result = await safeService.proposeTransaction(
                safeAddress,
                transactionData.to,
                transactionData.value,
                transactionData.data,
                description || transactionData.description
            );
            
            res.json({
                success: true,
                data: {
                    safeTransactionHash: result.safeTransactionHash,
                    transactionData,
                    fee,
                    feeRecipient,
                    message: 'Set minting fee transaction proposed successfully'
                }
            });
        } catch (error) {
            console.error('Error setting minting fee:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route POST /api/wallet/admin/toggle-public-mint
 * @desc Toggle public minting through Gnosis Safe
 * @access Admin
 */
router.post('/admin/toggle-public-mint',
    walletLimiter,
    [
        body('enabled')
            .isBoolean()
            .withMessage('Enabled must be boolean'),
        body('safeAddress')
            .isEthereumAddress()
            .withMessage('Invalid safe address'),
        body('description')
            .optional()
            .isString()
            .isLength({ max: 200 })
            .withMessage('Description must be max 200 characters')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { enabled, safeAddress, description } = req.body;
            
            const walletService = new WalletService(req.app.locals.config);
            const safeService = new SafeService(req.app.locals.config);
            
            // Create transaction data for toggling public mint
            const transactionData = walletService.createTogglePublicMintData(enabled);
            
            // Propose transaction to Gnosis Safe
            const result = await safeService.proposeTransaction(
                safeAddress,
                transactionData.to,
                transactionData.value,
                transactionData.data,
                description || transactionData.description
            );
            
            res.json({
                success: true,
                data: {
                    safeTransactionHash: result.safeTransactionHash,
                    transactionData,
                    enabled,
                    message: 'Toggle public mint transaction proposed successfully'
                }
            });
        } catch (error) {
            console.error('Error toggling public mint:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route GET /api/wallet/events/wallets
 * @desc Get wallet created events
 * @access Public
 */
router.get('/events/wallets',
    walletLimiter,
    [
        query('fromBlock')
            .optional()
            .isNumeric()
            .withMessage('Invalid from block'),
        query('toBlock')
            .optional()
            .isNumeric()
            .withMessage('Invalid to block'),
        query('limit')
            .optional()
            .isInt({ min: 1, max: 1000 })
            .withMessage('Limit must be between 1 and 1000')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const fromBlock = req.query.fromBlock || 'latest';
            const toBlock = req.query.toBlock || 'latest';
            const limit = parseInt(req.query.limit) || 100;
            
            const walletService = new WalletService(req.app.locals.config);
            const events = await walletService.getWalletCreatedEvents(fromBlock, toBlock, limit);
            
            res.json({
                success: true,
                data: events
            });
        } catch (error) {
            console.error('Error getting wallet events:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route GET /api/wallet/events/tokens
 * @desc Get token minted events
 * @access Public
 */
router.get('/events/tokens',
    walletLimiter,
    [
        query('fromBlock')
            .optional()
            .isNumeric()
            .withMessage('Invalid from block'),
        query('toBlock')
            .optional()
            .isNumeric()
            .withMessage('Invalid to block'),
        query('limit')
            .optional()
            .isInt({ min: 1, max: 1000 })
            .withMessage('Limit must be between 1 and 1000')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const fromBlock = req.query.fromBlock || 'latest';
            const toBlock = req.query.toBlock || 'latest';
            const limit = parseInt(req.query.limit) || 100;
            
            const walletService = new WalletService(req.app.locals.config);
            const events = await walletService.getMetadataTokenMintedEvents(fromBlock, toBlock, limit);
            
            res.json({
                success: true,
                data: events
            });
        } catch (error) {
            console.error('Error getting token events:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route GET /api/wallet/events/batch
 * @desc Get batch minted events
 * @access Public
 */
router.get('/events/batch',
    walletLimiter,
    [
        query('fromBlock')
            .optional()
            .isNumeric()
            .withMessage('Invalid from block'),
        query('toBlock')
            .optional()
            .isNumeric()
            .withMessage('Invalid to block'),
        query('limit')
            .optional()
            .isInt({ min: 1, max: 1000 })
            .withMessage('Limit must be between 1 and 1000')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const fromBlock = req.query.fromBlock || 'latest';
            const toBlock = req.query.toBlock || 'latest';
            const limit = parseInt(req.query.limit) || 100;
            
            const walletService = new WalletService(req.app.locals.config);
            const events = await walletService.getBatchMintedEvents(fromBlock, toBlock, limit);
            
            res.json({
                success: true,
                data: events
            });
        } catch (error) {
            console.error('Error getting batch events:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route GET /api/wallet/sample/:type
 * @desc Generate sample metadata JSON
 * @access Public
 */
router.get('/sample/:type',
    walletLimiter,
    [
        param('type')
            .isIn(['transaction', 'user', 'asset'])
            .withMessage('Type must be transaction, user, or asset')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { type } = req.params;
            const customData = req.query;
            
            const sampleMetadata = WalletService.generateSampleMetadata(type, customData);
            const validation = WalletService.validateMetadata(sampleMetadata);
            
            res.json({
                success: true,
                data: {
                    type,
                    metadata: sampleMetadata,
                    parsed: JSON.parse(sampleMetadata),
                    validation
                }
            });
        } catch (error) {
            console.error('Error generating sample metadata:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

/**
 * @route POST /api/wallet/validate
 * @desc Validate metadata JSON
 * @access Public
 */
router.post('/validate',
    walletLimiter,
    [
        body('metadataJson')
            .isString()
            .withMessage('Metadata JSON must be string')
    ],
    validateRequest,
    async (req, res) => {
        try {
            const { metadataJson } = req.body;
            const validation = WalletService.validateMetadata(metadataJson);
            
            res.json({
                success: true,
                data: validation
            });
        } catch (error) {
            console.error('Error validating metadata:', error);
            res.status(500).json({
                success: false,
                error: error.message
            });
        }
    }
);

module.exports = router;