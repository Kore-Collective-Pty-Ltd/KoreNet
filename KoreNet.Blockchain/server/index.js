const express = require('express');
const cors = require('cors');
const helmet = require('helmet');
const compression = require('compression');
const rateLimit = require('express-rate-limit');
const morgan = require('morgan');
const dotenv = require('dotenv');
const winston = require('winston');

// Load environment variables
dotenv.config();

// Import routes and services
const safeRoutes = require('./routes/safe');
const tokenRoutes = require('./routes/token');
const splitRoutes = require('./routes/split');
const walletRoutes = require('./routes/wallet');
const healthRoutes = require('./routes/health');
const SafeService = require('./services/SafeService');
const TokenService = require('./services/TokenService');
const SplitService = require('./services/SplitService');
const WalletService = require('./services/WalletService');

// Configure logger
const logger = winston.createLogger({
    level: process.env.LOG_LEVEL || 'info',
    format: winston.format.combine(
        winston.format.timestamp(),
        winston.format.errors({ stack: true }),
        winston.format.json()
    ),
    transports: [
        new winston.transports.File({ filename: 'logs/error.log', level: 'error' }),
        new winston.transports.File({ filename: 'logs/combined.log' }),
        new winston.transports.Console({
            format: winston.format.combine(
                winston.format.colorize(),
                winston.format.simple()
            )
        })
    ]
});

// Create Express app
const app = express();
const PORT = process.env.PORT || 3000;
const NODE_ENV = process.env.NODE_ENV || 'development';

// =================================
// Security & Middleware
// =================================

// Security headers
app.use(helmet({
    contentSecurityPolicy: {
        directives: {
            defaultSrc: ["'self'"],
            styleSrc: ["'self'", "'unsafe-inline'"],
            scriptSrc: ["'self'"],
            imgSrc: ["'self'", "data:", "https:"],
        },
    },
    hsts: {
        maxAge: 31536000,
        includeSubDomains: true,
        preload: true
    }
}));

// CORS configuration
const corsOptions = {
    origin: process.env.ALLOWED_ORIGINS ? process.env.ALLOWED_ORIGINS.split(',') : ['http://localhost:3000'],
    credentials: true,
    optionsSuccessStatus: 200
};
app.use(cors(corsOptions));

// Compression
app.use(compression());

// Rate limiting
const limiter = rateLimit({
    windowMs: 15 * 60 * 1000, // 15 minutes
    max: process.env.RATE_LIMIT_MAX || 100, // Limit each IP to 100 requests per windowMs
    message: {
        error: 'Too many requests from this IP, please try again later.',
        retryAfter: '15 minutes'
    },
    standardHeaders: true,
    legacyHeaders: false,
});
app.use('/api/', limiter);

// Stricter rate limiting for sensitive endpoints
const strictLimiter = rateLimit({
    windowMs: 15 * 60 * 1000, // 15 minutes
    max: 10, // Limit to 10 requests per windowMs
    message: {
        error: 'Too many sensitive requests from this IP, please try again later.',
        retryAfter: '15 minutes'
    }
});

// Body parsing
app.use(express.json({ limit: '10mb' }));
app.use(express.urlencoded({ extended: true, limit: '10mb' }));

// Request logging
app.use(morgan('combined', {
    stream: {
        write: (message) => logger.info(message.trim())
    }
}));

// =================================
// Global Error Handler
// =================================

const errorHandler = (err, req, res, next) => {
    logger.error('Unhandled error:', {
        error: err.message,
        stack: err.stack,
        url: req.url,
        method: req.method,
        ip: req.ip
    });

    // Don't leak error details in production
    const isDevelopment = NODE_ENV === 'development';
    
    res.status(err.status || 500).json({
        error: isDevelopment ? err.message : 'Internal server error',
        ...(isDevelopment && { stack: err.stack })
    });
};

// =================================
// Initialize Services
// =================================

let safeService, tokenService, splitService, walletService;

const hasValidPrivateKey = (privateKey) => /^0x[0-9a-fA-F]{64}$/.test(privateKey || '');

const createBlockchainService = (serviceName, ServiceType, options) => {
    if (!hasValidPrivateKey(options.privateKey)) {
        logger.warn(`${serviceName} not initialized: PRIVATE_KEY is missing or invalid; service will run in degraded read-only mode`);
        return null;
    }

    try {
        return new ServiceType(options);
    } catch (error) {
        logger.error(`${serviceName} initialization failed; service will run in degraded mode`, {
            error: error.message,
            stack: error.stack
        });
        return null;
    }
};

const initializeServices = async () => {
    try {
        logger.info('Initializing blockchain services...');
        const commonOptions = {
            network: process.env.NETWORK || 'mainnet',
            privateKey: process.env.PRIVATE_KEY,
            rpcUrl: process.env.RPC_URL
        };
        
        // Initialize Safe Service
        safeService = createBlockchainService('SafeService', SafeService, {
            ...commonOptions,
            safeAddress: process.env.GNOSIS_SAFE_ADDRESS,
        });
        
        // Initialize Token Service
        tokenService = createBlockchainService('TokenService', TokenService, {
            ...commonOptions,
            tokenAddress: process.env.KORE_STABLE_ADDRESS,
        });
        
        // Initialize Split Service
        splitService = createBlockchainService('SplitService', SplitService, {
            ...commonOptions,
            splitAddress: process.env.SPLIT_FORWARDER_ADDRESS,
        });
        
        // Initialize Wallet Service
        walletService = createBlockchainService('WalletService', WalletService, {
            ...commonOptions,
            walletAddress: process.env.MASTER_WALLET_ADDRESS,
        });
        
        // Store config for route access
        app.locals.config = {
            network: process.env.NETWORK || 'mainnet',
            safeAddress: process.env.GNOSIS_SAFE_ADDRESS,
            tokenAddress: process.env.KORE_STABLE_ADDRESS,
            splitAddress: process.env.SPLIT_FORWARDER_ADDRESS,
            walletAddress: process.env.MASTER_WALLET_ADDRESS,
            privateKey: process.env.PRIVATE_KEY,
            rpcUrl: process.env.RPC_URL
        };
        
        logger.info('✅ Blockchain server initialization complete', {
            safeConfigured: Boolean(safeService),
            tokenConfigured: Boolean(tokenService),
            splitConfigured: Boolean(splitService),
            walletConfigured: Boolean(walletService)
        });
        
    } catch (error) {
        logger.error('❌ Failed to initialize services:', error);
        process.exit(1);
    }
};

// =================================
// Routes
// =================================

// Health check
app.use('/health', healthRoutes);

// API routes with services injection
app.use('/api/safe', (req, res, next) => {
    req.safeService = safeService;
    next();
}, strictLimiter, safeRoutes);

app.use('/api/token', (req, res, next) => {
    req.tokenService = tokenService;
    next();
}, tokenRoutes);

app.use('/api/split', (req, res, next) => {
    req.splitService = splitService;
    next();
}, splitRoutes);

app.use('/api/wallet', walletRoutes);

// Root endpoint
app.get('/', (req, res) => {
    res.json({
        service: 'KorePay Server',
        version: '7.7.7',
        status: 'operational',
        network: process.env.NETWORK || 'mainnet',
        timestamp: new Date().toISOString(),
        endpoints: {
            health: '/health',
            safe: '/api/safe',
            token: '/api/token',
            split: '/api/split',
            wallet: '/api/wallet'
        }
    });
});

// 404 handler
app.use('*', (req, res) => {
    res.status(404).json({
        error: 'Endpoint not found',
        path: req.originalUrl,
        method: req.method
    });
});

// Global error handler
app.use(errorHandler);

// =================================
// Server Startup
// =================================

const startServer = async () => {
    try {
        // Initialize services first
        await initializeServices();
        
        // Start server
        const server = app.listen(PORT, () => {
            logger.info(`🚀 KorePay Server started successfully`);
            logger.info(`📡 Environment: ${NODE_ENV}`);
            logger.info(`🌐 Network: ${process.env.NETWORK || 'mainnet'}`);
            logger.info(`🔗 Server: http://localhost:${PORT}`);
            logger.info(`🏦 Safe: ${process.env.GNOSIS_SAFE_ADDRESS || 'Not configured'}`);
            logger.info(`💰 Token: ${process.env.KORE_STABLE_ADDRESS || 'Not configured'}`);
            logger.info(`💸 Split: ${process.env.SPLIT_FORWARDER_ADDRESS || 'Not configured'}`);
            logger.info(`🔐 Wallet: ${process.env.MASTER_WALLET_ADDRESS || 'Not configured'}`);
        });
        
        // Graceful shutdown
        process.on('SIGTERM', () => {
            logger.info('SIGTERM received. Shutting down gracefully...');
            server.close(() => {
                logger.info('Server closed');
                process.exit(0);
            });
        });
        
        process.on('SIGINT', () => {
            logger.info('SIGINT received. Shutting down gracefully...');
            server.close(() => {
                logger.info('Server closed');
                process.exit(0);
            });
        });
        
    } catch (error) {
        logger.error('❌ Failed to start server:', error);
        process.exit(1);
    }
};

// Handle uncaught exceptions
process.on('uncaughtException', (error) => {
    logger.error('Uncaught Exception:', error);
    process.exit(1);
});

process.on('unhandledRejection', (reason, promise) => {
    logger.error('Unhandled Rejection at:', promise, 'reason:', reason);
});

// Start the server
if (require.main === module) {
    startServer();
}

module.exports = app;