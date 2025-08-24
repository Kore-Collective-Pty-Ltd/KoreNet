const express = require('express');
const cors = require('cors');
const helmet = require('helmet');
const morgan = require('morgan');
const compression = require('compression');
const rateLimit = require('express-rate-limit');
require('dotenv').config();

const logger = require('./utils/logger');
const errorHandler = require('./middleware/errorHandler');
const { collectMetrics, metricsCollector } = require('./middleware/metrics');

const authRoutes = require('./routes/authRoutes');
const korehostRoutes = require('./routes/korehostRoutes');

const app = express();
const PORT = process.env.PORT || 8080;

app.use(helmet({
  contentSecurityPolicy: {
    directives: {
      defaultSrc: ["'self'"],
      styleSrc: ["'self'", "'unsafe-inline'"],
      scriptSrc: ["'self'"],
      imgSrc: ["'self'", "data:", "https:"],
    },
  },
}));

app.use(cors({
  origin: process.env.ALLOWED_ORIGINS?.split(',') || ['http://localhost:3000', 'https://cryptohost.korenet.cloud'],
  credentials: true
}));

app.use(compression());

const limiter = rateLimit({
  windowMs: 15 * 60 * 1000,
  max: 100,
  message: 'Too many requests from this IP, please try again later.',
  standardHeaders: true,
  legacyHeaders: false,
});
app.use(limiter);

app.use(morgan('combined', {
  stream: {
    write: (message) => logger.info(message.trim())
  }
}));

app.use(express.json({ limit: '10mb' }));
app.use(express.urlencoded({ extended: true, limit: '10mb' }));

app.use(collectMetrics);

app.get('/health', (req, res) => {
  res.json({
    status: 'healthy',
    timestamp: new Date().toISOString(),
    uptime: process.uptime(),
    version: '1.0.0',
    service: 'cryptohost-service'
  });
});

app.get('/metrics', (req, res) => {
  res.json(metricsCollector.getMetrics());
});

app.use('/api/v1/cryptohost', authRoutes);
app.use('/api/korehost', korehostRoutes);

app.get('/', (req, res) => {
  res.json({
    service: 'CryptoHost Service',
    version: '1.0.0',
    description: 'SSH CRYPTOHOST with file processing, escrow, and compliance',
    patented_by: 'Livinci Codex • General Benjii • KoreID',
    endpoints: {
      auth: '/api/v1/cryptohost',
      korehost: '/api/korehost',
      health: '/health',
      metrics: '/metrics'
    }
  });
});

app.use('*', (req, res) => {
  res.status(404).json({
    error: 'Not Found',
    message: 'The requested endpoint does not exist'
  });
});

app.use(errorHandler);

const server = app.listen(PORT, '0.0.0.0', () => {
  logger.info(`CryptoHost Service started on port ${PORT}`);
  logger.info('Service endpoints:');
  logger.info('  - Health: /health');
  logger.info('  - Metrics: /metrics');
  logger.info('  - Auth: /api/v1/cryptohost');
  logger.info('  - KoreHost: /api/korehost');
});

process.on('SIGTERM', () => {
  logger.info('SIGTERM received, shutting down gracefully');
  server.close(() => {
    logger.info('Process terminated');
    process.exit(0);
  });
});

process.on('SIGINT', () => {
  logger.info('SIGINT received, shutting down gracefully');
  server.close(() => {
    logger.info('Process terminated');
    process.exit(0);
  });
});

module.exports = app;
