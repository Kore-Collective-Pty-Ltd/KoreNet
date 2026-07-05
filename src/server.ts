import express from 'express';
import { Server } from 'http';
import { WebSocketServer } from 'ws';
import cors from 'cors';
import helmet from 'helmet';
import rateLimit from 'express-rate-limit';

import { Logger } from './utils/logger';
import { UFGTransactionEngine } from './core/ufg/UFGTransactionEngine';
import { ArkKeyTekSecurityService } from './core/security/ArkKeyTekSecurityService';
import { UniversalLiquidityLedger } from './core/liquidity/UniversalLiquidityLedger';
import { ROOTOracleSystem } from './core/oracles/ROOTOracleSystem';
import { SwiftTranslationService } from './services/swift/SwiftTranslationService';
import { ElectronicSovereignCloudService } from './services/sovereignty/ElectronicSovereignCloudService';
import { KoreGatewayApplications } from './applications/KoreGatewayApplications';
import { FrontlinersArbitrationSystem } from './services/crisis/FrontlinersArbitrationSystem';
import { RazorpayService } from './services/razorpay/RazorpayService';

/**
 * Main KoreGateway PASSPORT Server
 * Orchestrates all components of the F.T.P. KoreGateway PASSPORT system
 */
export class KoreGatewayServer {
    private app: express.Application;
    private server: Server;
    private wsServer: WebSocketServer;
    private logger: Logger;
    private port: number;

    // Core Services
    private ufgEngine: UFGTransactionEngine;
    private arkKeyTek: ArkKeyTekSecurityService;
    private liquidityLedger: UniversalLiquidityLedger;
    private rootOracles: ROOTOracleSystem;
    private swiftTranslation: SwiftTranslationService;
    private sovereignClouds: ElectronicSovereignCloudService;
    private applications: KoreGatewayApplications;
    private frontliners: FrontlinersArbitrationSystem;

    constructor(port: number = 8080) {
        this.port = port;
        this.logger = new Logger('KoreGatewayServer');
        this.app = express();
        this.initializeServices();
        this.setupMiddleware();
        this.setupRoutes();
        this.setupWebSocket();
    }

    /**
     * Initialize all core services
     */
    private initializeServices(): void {
        this.logger.info('Initializing KoreGateway PASSPORT services...');

        // Initialize core components
        this.ufgEngine = new UFGTransactionEngine();
        this.arkKeyTek = new ArkKeyTekSecurityService();
        this.liquidityLedger = new UniversalLiquidityLedger();
        this.rootOracles = new ROOTOracleSystem();
        
        // Initialize service layers
        this.swiftTranslation = new SwiftTranslationService();
        this.sovereignClouds = new ElectronicSovereignCloudService();
        this.applications = new KoreGatewayApplications();
        this.frontliners = new FrontlinersArbitrationSystem();

        this.logger.info('All services initialized successfully');
    }

    /**
     * Setup Express middleware
     */
    private setupMiddleware(): void {
        // Security middleware
        this.app.use(helmet({
            contentSecurityPolicy: {
                directives: {
                    defaultSrc: ["'self'"],
                    scriptSrc: ["'self'", "'unsafe-inline'"],
                    styleSrc: ["'self'", "'unsafe-inline'"],
                    imgSrc: ["'self'", "data:", "https:"],
                }
            },
            crossOriginEmbedderPolicy: false
        }));

        // CORS configuration
        this.app.use(cors({
            origin: process.env.ALLOWED_ORIGINS?.split(',') || ['http://localhost:3000'],
            credentials: true,
            methods: ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'],
            allowedHeaders: ['Content-Type', 'Authorization', 'X-Requested-With']
        }));

        // Rate limiting
        const limiter = rateLimit({
            windowMs: 15 * 60 * 1000, // 15 minutes
            max: 1000, // limit each IP to 1000 requests per windowMs
            message: 'Too many requests from this IP, please try again later.',
            standardHeaders: true,
            legacyHeaders: false
        });
        this.app.use(limiter);

        // Body parsing
        this.app.use(express.json({ limit: '10mb' }));
        this.app.use(express.urlencoded({ extended: true, limit: '10mb' }));

        // Request logging
        this.app.use((req, res, next) => {
            this.logger.info('HTTP Request', {
                method: req.method,
                url: req.url,
                ip: req.ip,
                userAgent: req.get('User-Agent')
            });
            next();
        });
    }

    /**
     * Setup API routes
     */
    private setupRoutes(): void {
        // Health check
        this.app.get('/health', (req, res) => {
            res.json({
                status: 'healthy',
                timestamp: new Date().toISOString(),
                version: '1.0.0',
                services: {
                    ufgEngine: 'online',
                    arkKeyTek: 'online',
                    liquidityLedger: 'online',
                    rootOracles: 'online',
                    swiftTranslation: 'online',
                    sovereignClouds: 'online',
                    applications: 'online',
                    frontliners: 'online'
                }
            });
        });

        // UFG Transaction routes
        this.app.post('/api/v1/transactions', async (req, res) => {
            try {
                const transaction = await this.ufgEngine.createTransaction(req.body);
                res.status(201).json({ success: true, transaction });
            } catch (error) {
                this.logger.error('Transaction creation error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        this.app.get('/api/v1/transactions/:id', async (req, res) => {
            try {
                const transaction = await this.ufgEngine.getTransaction(req.params.id);
                if (!transaction) {
                    return res.status(404).json({ success: false, error: 'Transaction not found' });
                }
                res.json({ success: true, transaction });
            } catch (error) {
                this.logger.error('Transaction retrieval error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // SWIFT Translation routes
        this.app.post('/api/v1/swift/translate', async (req, res) => {
            try {
                const { messageType, swiftMessage } = req.body;
                let result;
                
                if (messageType === 'MT103') {
                    result = await this.swiftTranslation.translateMT103ToUFG(swiftMessage);
                } else if (messageType === 'MT798') {
                    result = await this.swiftTranslation.translateMT798ToUFG(swiftMessage);
                } else {
                    return res.status(400).json({ success: false, error: 'Unsupported message type' });
                }
                
                res.json({ success: true, ufgTransaction: result });
            } catch (error) {
                this.logger.error('SWIFT translation error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // Liquidity routes
        this.app.get('/api/v1/liquidity/pools', async (req, res) => {
            try {
                const pools = await this.liquidityLedger.getAllPools();
                res.json({ success: true, pools });
            } catch (error) {
                this.logger.error('Liquidity pools retrieval error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        this.app.post('/api/v1/liquidity/route', async (req, res) => {
            try {
                const { fromCurrency, toCurrency, amount } = req.body;
                const route = await this.liquidityLedger.findOptimalRoute(fromCurrency, toCurrency, amount);
                res.json({ success: true, route });
            } catch (error) {
                this.logger.error('Liquidity routing error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // Sovereign Cloud routes
        this.app.get('/api/v1/sovereign/clouds', (req, res) => {
            try {
                const clouds = this.sovereignClouds.getSovereignClouds();
                res.json({ success: true, clouds });
            } catch (error) {
                this.logger.error('Sovereign clouds retrieval error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        this.app.post('/api/v1/sovereign/validate-compliance', async (req, res) => {
            try {
                const { transaction, sourceJurisdiction, targetJurisdiction } = req.body;
                const validation = await this.sovereignClouds.validateCompliance(
                    transaction, 
                    sourceJurisdiction, 
                    targetJurisdiction
                );
                res.json({ success: true, validation });
            } catch (error) {
                this.logger.error('Compliance validation error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // Applications routes
        this.app.get('/api/v1/applications', (req, res) => {
            try {
                const applications = this.applications.getAllApplications().map(app => ({
                    name: app.name,
                    description: app.description,
                    status: app.getStatus()
                }));
                res.json({ success: true, applications });
            } catch (error) {
                this.logger.error('Applications retrieval error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // Crisis management routes
        this.app.get('/api/v1/crisis/status', (req, res) => {
            try {
                const status = this.frontliners.getSystemStatus();
                res.json({ success: true, status });
            } catch (error) {
                this.logger.error('Crisis status retrieval error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        this.app.post('/api/v1/crisis/detect', async (req, res) => {
            try {
                const { indicators } = req.body;
                const response = await this.frontliners.detectCrisis(indicators);
                res.json({ success: true, response });
            } catch (error) {
                this.logger.error('Crisis detection error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // Security routes
        this.app.post('/api/v1/security/encrypt', async (req, res) => {
            try {
                const { data } = req.body;
                const encrypted = await this.arkKeyTek.encrypt(data);
                res.json({ success: true, encrypted });
            } catch (error) {
                this.logger.error('Encryption error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // Oracle routes
        this.app.get('/api/v1/oracles/data/:type', async (req, res) => {
            try {
                const { type } = req.params;
                const data = await this.rootOracles.getOracleData(type);
                res.json({ success: true, data });
            } catch (error) {
                this.logger.error('Oracle data retrieval error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // ========== Razorpay Payment Gateway Routes ==========
        const razorpayService = new RazorpayService();

        // Create Razorpay order
        this.app.post('/gateway/razorpay/order', async (req, res) => {
            try {
                const order = await razorpayService.createOrder(req.body);
                res.json({
                    success: true,
                    order,
                    keyId: razorpayService.getKeyId(),
                });
            } catch (error) {
                this.logger.error('Razorpay order creation error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // Verify Razorpay payment
        this.app.post('/gateway/razorpay/verify', async (req, res) => {
            try {
                const { razorpay_order_id, razorpay_payment_id, razorpay_signature } = req.body;
                const result = await razorpayService.verifyAndFetchPayment({
                    razorpay_order_id,
                    razorpay_payment_id,
                    razorpay_signature,
                });

                if (result.verified) {
                    res.json({ success: true, verified: true, payment: result.payment });
                } else {
                    res.status(400).json({ success: false, verified: false, error: 'Payment verification failed' });
                }
            } catch (error) {
                this.logger.error('Razorpay verification error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // Razorpay refund
        this.app.post('/gateway/razorpay/refund', async (req, res) => {
            try {
                const refund = await razorpayService.refund(req.body);
                res.json({ success: true, refund });
            } catch (error) {
                this.logger.error('Razorpay refund error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // Fetch Razorpay payment details
        this.app.get('/gateway/razorpay/payment/:id', async (req, res) => {
            try {
                const payment = await razorpayService.fetchPayment(req.params.id);
                res.json({ success: true, payment });
            } catch (error) {
                this.logger.error('Razorpay payment fetch error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // Razorpay webhook handler
        this.app.post('/gateway/razorpay/webhook', async (req, res) => {
            try {
                const signature = req.headers['x-razorpay-signature'] as string;
                const body = JSON.stringify(req.body);

                const isValid = razorpayService.verifyWebhookSignature(body, signature);
                if (!isValid) {
                    return res.status(400).json({ success: false, error: 'Invalid webhook signature' });
                }

                const eventType = req.body.event;
                const result = await razorpayService.processWebhook(eventType, req.body.payload);
                res.json({ success: true, result });
            } catch (error) {
                this.logger.error('Razorpay webhook error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // Razorpay health check
        this.app.get('/gateway/razorpay/health', async (req, res) => {
            try {
                const health = await razorpayService.healthCheck();
                res.json({ success: true, ...health });
            } catch (error) {
                this.logger.error('Razorpay health check error', { error });
                res.status(500).json({ success: false, error: error.message });
            }
        });

        // Error handling middleware
        this.app.use((error: Error, req: express.Request, res: express.Response, next: express.NextFunction) => {
            this.logger.error('Unhandled error', { error: error.message, stack: error.stack });
            res.status(500).json({
                success: false,
                error: 'Internal server error',
                message: process.env.NODE_ENV === 'development' ? error.message : 'Something went wrong'
            });
        });

        // 404 handler
        this.app.use('*', (req, res) => {
            res.status(404).json({
                success: false,
                error: 'Endpoint not found',
                path: req.originalUrl
            });
        });
    }

    /**
     * Setup WebSocket server for real-time updates
     */
    private setupWebSocket(): void {
        this.wsServer = new WebSocketServer({ noServer: true });

        this.wsServer.on('connection', (ws, request) => {
            this.logger.info('WebSocket connection established', { 
                ip: request.socket.remoteAddress 
            });

            ws.on('message', (message) => {
                try {
                    const data = JSON.parse(message.toString());
                    this.handleWebSocketMessage(ws, data);
                } catch (error) {
                    this.logger.error('WebSocket message error', { error });
                    ws.send(JSON.stringify({ error: 'Invalid message format' }));
                }
            });

            ws.on('close', () => {
                this.logger.info('WebSocket connection closed');
            });

            ws.on('error', (error) => {
                this.logger.error('WebSocket error', { error });
            });

            // Send welcome message
            ws.send(JSON.stringify({
                type: 'welcome',
                message: 'Connected to KoreGateway PASSPORT',
                timestamp: new Date().toISOString()
            }));
        });

        // Setup real-time event forwarding
        this.setupRealTimeEvents();
    }

    /**
     * Setup real-time event forwarding to WebSocket clients
     */
    private setupRealTimeEvents(): void {
        // UFG Engine events
        this.ufgEngine.on('transactionCreated', (data) => {
            this.broadcastToWebSockets({
                type: 'transaction_created',
                data,
                timestamp: new Date().toISOString()
            });
        });

        this.ufgEngine.on('transactionStatusChanged', (data) => {
            this.broadcastToWebSockets({
                type: 'transaction_status_changed',
                data,
                timestamp: new Date().toISOString()
            });
        });

        // SWIFT Translation events
        this.swiftTranslation.on('mt103Translated', (data) => {
            this.broadcastToWebSockets({
                type: 'swift_translation',
                data,
                timestamp: new Date().toISOString()
            });
        });

        // Crisis events
        this.frontliners.on('crisisDetected', (data) => {
            this.broadcastToWebSockets({
                type: 'crisis_detected',
                data,
                timestamp: new Date().toISOString()
            });
        });

        // Liquidity events
        this.liquidityLedger.on('poolUpdated', (data) => {
            this.broadcastToWebSockets({
                type: 'liquidity_pool_updated',
                data,
                timestamp: new Date().toISOString()
            });
        });
    }

    /**
     * Handle WebSocket messages
     */
    private handleWebSocketMessage(ws: any, data: any): void {
        switch (data.type) {
            case 'subscribe':
                // Handle subscription to specific events
                ws.send(JSON.stringify({
                    type: 'subscription_confirmed',
                    events: data.events || ['all']
                }));
                break;
            
            case 'ping':
                ws.send(JSON.stringify({
                    type: 'pong',
                    timestamp: new Date().toISOString()
                }));
                break;
            
            default:
                ws.send(JSON.stringify({
                    type: 'error',
                    message: 'Unknown message type'
                }));
        }
    }

    /**
     * Broadcast message to all WebSocket clients
     */
    private broadcastToWebSockets(message: any): void {
        this.wsServer.clients.forEach((client) => {
            if (client.readyState === 1) { // WebSocket.OPEN
                client.send(JSON.stringify(message));
            }
        });
    }

    /**
     * Start the server
     */
    public async start(): Promise<void> {
        try {
            this.logger.info('Starting KoreGateway PASSPORT server...');

            // Initialize all services
            await this.initializeAllServices();

            // Start HTTP server
            this.server = this.app.listen(this.port, () => {
                this.logger.info(`KoreGateway PASSPORT server running on port ${this.port}`);
                this.logger.info('Services status:', {
                    ufgEngine: 'operational',
                    arkKeyTek: 'operational',
                    liquidityLedger: 'operational',
                    rootOracles: 'operational',
                    swiftTranslation: 'operational',
                    sovereignClouds: 'operational',
                    applications: 'operational',
                    frontliners: 'operational'
                });
            });

            // Handle WebSocket upgrade
            this.server.on('upgrade', (request, socket, head) => {
                this.wsServer.handleUpgrade(request, socket, head, (ws) => {
                    this.wsServer.emit('connection', ws, request);
                });
            });

            // Graceful shutdown handling
            process.on('SIGTERM', () => this.shutdown());
            process.on('SIGINT', () => this.shutdown());

        } catch (error) {
            this.logger.error('Failed to start server', { error });
            throw error;
        }
    }

    /**
     * Initialize all services
     */
    private async initializeAllServices(): Promise<void> {
        await Promise.all([
            this.ufgEngine.initialize(),
            this.arkKeyTek.initialize(),
            this.liquidityLedger.initialize(),
            this.rootOracles.initialize()
        ]);

        // Initialize applications
        const apps = this.applications.getAllApplications();
        await Promise.all(apps.map(app => app.initialize()));

        this.logger.info('All services initialized successfully');
    }

    /**
     * Graceful shutdown
     */
    public async shutdown(): Promise<void> {
        this.logger.info('Shutting down KoreGateway PASSPORT server...');

        try {
            // Close WebSocket server
            this.wsServer.close();

            // Close HTTP server
            if (this.server) {
                this.server.close();
            }

            // Shutdown services
            await this.ufgEngine.shutdown();
            await this.arkKeyTek.shutdown();
            await this.liquidityLedger.shutdown();
            await this.rootOracles.shutdown();

            this.logger.info('Server shutdown complete');
            process.exit(0);

        } catch (error) {
            this.logger.error('Error during shutdown', { error });
            process.exit(1);
        }
    }

    /**
     * Get server instance for testing
     */
    public getServer(): Server {
        return this.server;
    }

    /**
     * Get Express app for testing
     */
    public getApp(): express.Application {
        return this.app;
    }
}
