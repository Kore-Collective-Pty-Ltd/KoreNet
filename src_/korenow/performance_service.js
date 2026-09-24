/**
 * KoreNow Performance Enhancement Service
 * Ultra-high performance blockchain optimization with aggressive caching
 */

const express = require('express');
const cluster = require('cluster');
const os = require('os');
const redis = require('redis');
const compression = require('compression');
const helmet = require('helmet');
const cors = require('cors');
const rateLimit = require('express-rate-limit');
const slowDown = require('express-slow-down');
const NodeCache = require('node-cache');
const winston = require('winston');

// Configure logging
const logger = winston.createLogger({
    level: 'info',
    format: winston.format.combine(
        winston.format.timestamp(),
        winston.format.json()
    ),
    transports: [
        new winston.transports.Console(),
        new winston.transports.File({ filename: 'korenow-performance.log' })
    ]
});

class KoreNowPerformance {
    constructor() {
        this.app = express();
        this.port = process.env.PORT || 9000;
        this.productionMode = process.env.PRODUCTION_MODE === 'true';
        this.strictFailGate = process.env.STRICT_FAIL_GATE !== 'false';
        this.allowSyntheticProcessing = process.env.ALLOW_SYNTHETIC_PROCESSING === 'true';
        this.performanceMode = process.env.PERFORMANCE_MODE || 'ultra-high';
        this.cdnEnabled = process.env.CDN_ENABLED === 'true';
        this.cachingStrategy = process.env.CACHING_STRATEGY || 'aggressive';
        this.autoScaling = process.env.AUTO_SCALING === 'true';

        this.validateProductionReadiness();
        
        // Initialize caching systems
        this.initializeCaching();
        this.setupMiddleware();
        this.setupRoutes();
        
        logger.info(`KoreNow Performance initialized - Mode: ${this.performanceMode}`);
    }

    validateProductionReadiness() {
        if (!this.productionMode || !this.strictFailGate) {
            return;
        }

        const redisConnectionString = process.env.REDIS_CONNECTION_STRING;
        const issues = [];

        if (!redisConnectionString) {
            issues.push('REDIS_CONNECTION_STRING is required in production.');
        } else {
            const normalizedRedis = redisConnectionString.toLowerCase();
            if (normalizedRedis.includes('localhost') || normalizedRedis.includes('127.0.0.1') || normalizedRedis.includes('placeholder')) {
                issues.push('REDIS_CONNECTION_STRING points to a local or placeholder target.');
            }
        }

        if (!this.allowSyntheticProcessing) {
            issues.push('Synthetic optimization and data-processing handlers are not permitted in production. Set ALLOW_SYNTHETIC_PROCESSING=true only for an explicit temporary exception.');
        }

        if (issues.length > 0) {
            throw new Error(`KoreNow fail gate blocked startup: ${issues.join(' ')}`);
        }
    }

    initializeCaching() {
        // Redis cache for distributed caching
        const redisConnectionString = process.env.REDIS_CONNECTION_STRING;
        if (redisConnectionString) {
            this.redisClient = redis.createClient({
                url: redisConnectionString
            });
            this.redisClient.on('error', (err) => logger.error('Redis Client Error', err));
        }

        // In-memory cache for ultra-fast access
        this.memoryCache = new NodeCache({
            stdTTL: 300, // 5 minutes default TTL
            checkperiod: 60, // Check for expired keys every minute
            useClones: false, // Don't clone values for maximum performance
            maxKeys: 10000 // Maximum number of keys in memory
        });

        // Performance metrics cache
        this.metricsCache = new NodeCache({
            stdTTL: 30, // 30 seconds for metrics
            maxKeys: 1000
        });
    }

    setupMiddleware() {
        // Security headers
        this.app.use(helmet({
            contentSecurityPolicy: {
                directives: {
                    defaultSrc: ["'self'"],
                    styleSrc: ["'self'", "'unsafe-inline'"],
                    scriptSrc: ["'self'"],
                    imgSrc: ["'self'", "data:", "https:"],
                }
            }
        }));

        // CORS for API access
        this.app.use(cors({
            origin: this.productionMode ? ['https://korenet.cloud', 'https://*.korenet.cloud'] : true,
            methods: ['GET', 'POST', 'PUT', 'DELETE'],
            allowedHeaders: ['Content-Type', 'Authorization'],
            credentials: true
        }));

        // Compression for better performance
        this.app.use(compression({
            level: 6,
            threshold: 1024
        }));

        // Rate limiting for API protection
        const limiter = rateLimit({
            windowMs: 1 * 60 * 1000, // 1 minute
            max: this.performanceMode === 'ultra-high' ? 10000 : 1000, // High limits for performance mode
            message: 'Too many requests from this IP, please try again later.'
        });
        this.app.use('/api/', limiter);

        // Slow down repeated requests
        const speedLimiter = slowDown({
            windowMs: 1 * 60 * 1000, // 1 minute
            delayAfter: this.performanceMode === 'ultra-high' ? 1000 : 100,
            delayMs: 50
        });
        this.app.use('/api/', speedLimiter);

        // JSON parser with size limits
        this.app.use(express.json({ limit: '10mb' }));
        this.app.use(express.urlencoded({ extended: true, limit: '10mb' }));

        // Performance monitoring middleware
        this.app.use(this.performanceMonitoring.bind(this));
    }

    performanceMonitoring(req, res, next) {
        const startTime = Date.now();
        
        res.on('finish', () => {
            const duration = Date.now() - startTime;
            const route = req.route?.path || req.path;
            
            // Cache performance metrics
            const metricsKey = `metrics:${route}:${res.statusCode}`;
            const currentMetrics = this.metricsCache.get(metricsKey) || {
                count: 0,
                totalDuration: 0,
                avgDuration: 0
            };
            
            currentMetrics.count += 1;
            currentMetrics.totalDuration += duration;
            currentMetrics.avgDuration = currentMetrics.totalDuration / currentMetrics.count;
            
            this.metricsCache.set(metricsKey, currentMetrics);
            
            logger.info(`${req.method} ${route} - ${res.statusCode} - ${duration}ms`);
        });
        
        next();
    }

    setupRoutes() {
        // Health check endpoint
        this.app.get('/health', (req, res) => {
            const healthStatus = {
                status: 'healthy',
                service: 'korenow-performance',
                performance_mode: this.performanceMode,
                caching_strategy: this.cachingStrategy,
                cdn_enabled: this.cdnEnabled,
                auto_scaling: this.autoScaling,
                memory_usage: process.memoryUsage(),
                uptime: process.uptime(),
                timestamp: new Date().toISOString()
            };

            res.json(healthStatus);
        });

        // Performance optimization endpoint
        this.app.get('/api/performance/optimize', async (req, res) => {
            try {
                const cacheKey = 'performance:optimization:status';
                let optimizationData = this.memoryCache.get(cacheKey);

                if (!optimizationData) {
                    optimizationData = await this.performOptimization();
                    this.memoryCache.set(cacheKey, optimizationData, 60); // Cache for 1 minute
                }

                res.json({
                    optimization_status: 'active',
                    performance_gains: optimizationData,
                    cache_hit: optimizationData.cached || false,
                    timestamp: new Date().toISOString()
                });
            } catch (error) {
                logger.error('Performance optimization failed:', error);
                res.status(500).json({ error: 'Performance optimization failed' });
            }
        });

        // Cache management endpoint
        this.app.get('/api/cache/stats', (req, res) => {
            const cacheStats = {
                memory_cache: this.memoryCache.getStats(),
                redis_connected: this.redisClient?.isReady || false,
                caching_strategy: this.cachingStrategy,
                total_keys: this.memoryCache.keys().length
            };

            res.json(cacheStats);
        });

        // Performance metrics endpoint
        this.app.get('/api/metrics', (req, res) => {
            const allMetrics = {};
            const metricsKeys = this.metricsCache.keys();
            
            metricsKeys.forEach(key => {
                allMetrics[key] = this.metricsCache.get(key);
            });

            res.json({
                metrics: allMetrics,
                total_routes_monitored: metricsKeys.length,
                collection_time: new Date().toISOString()
            });
        });

        // High-performance data endpoint
        this.app.post('/api/data/process', async (req, res) => {
            try {
                const { data, processing_type } = req.body;
                const cacheKey = `processed:${processing_type}:${this.hashData(data)}`;

                // Check cache first for ultra-high performance
                let processedData = this.memoryCache.get(cacheKey);

                if (!processedData) {
                    processedData = await this.processDataHighPerformance(data, processing_type);
                    this.memoryCache.set(cacheKey, processedData, 300); // Cache for 5 minutes
                }

                res.json({
                    processed_data: processedData,
                    cache_hit: processedData.cached || false,
                    performance_mode: this.performanceMode,
                    processing_time_ms: processedData.processingTime || 0
                });
            } catch (error) {
                logger.error('Data processing failed:', error);
                res.status(500).json({ error: 'Data processing failed' });
            }
        });
    }

    async performOptimization() {
        const startTime = Date.now();
        
        // Simulate performance optimization algorithms
        const optimizations = {
            memory_optimization: 'active',
            cache_warming: 'completed',
            connection_pooling: 'optimized',
            query_optimization: 'enabled',
            cdn_preloading: this.cdnEnabled ? 'active' : 'disabled',
            load_balancing: 'distributed',
            auto_scaling_rules: this.autoScaling ? 'configured' : 'manual'
        };

        const processingTime = Date.now() - startTime;
        return {
            ...optimizations,
            processingTime,
            cached: false
        };
    }

    async processDataHighPerformance(data, processingType) {
        const startTime = Date.now();
        
        // High-performance data processing simulation
        let result = {
            original_size: JSON.stringify(data).length,
            processing_type: processingType,
            optimization_applied: true
        };

        // Simulate different processing types
        switch (processingType) {
            case 'blockchain_validation':
                result.validation_status = 'verified';
                result.hash = this.hashData(data);
                break;
            case 'transaction_processing':
                result.transaction_id = `tx_${Date.now()}`;
                result.status = 'processed';
                break;
            case 'data_compression':
                result.compression_ratio = '85%';
                result.compressed_size = Math.floor(result.original_size * 0.15);
                break;
            default:
                result.generic_processing = 'completed';
        }

        const processingTime = Date.now() - startTime;
        return {
            ...result,
            processingTime,
            cached: false
        };
    }

    hashData(data) {
        const crypto = require('crypto');
        return crypto.createHash('sha256').update(JSON.stringify(data)).digest('hex').substring(0, 16);
    }

    start() {
        if (cluster.isMaster && this.productionMode && this.autoScaling) {
            // Fork workers for maximum performance in production
            const numCPUs = os.cpus().length;
            logger.info(`Master ${process.pid} is running. Forking ${numCPUs} workers.`);

            for (let i = 0; i < numCPUs; i++) {
                cluster.fork();
            }

            cluster.on('exit', (worker, code, signal) => {
                logger.info(`Worker ${worker.process.pid} died. Restarting...`);
                cluster.fork();
            });
        } else {
            this.app.listen(this.port, () => {
                logger.info(`KoreNow Performance Service running on port ${this.port}`);
                logger.info(`Process PID: ${process.pid}`);
                logger.info(`Performance Mode: ${this.performanceMode}`);
            });
        }
    }
}

// Initialize and start the service
const koreNowService = new KoreNowPerformance();
koreNowService.start();

module.exports = KoreNowPerformance;