const express = require('express');
const cors = require('cors');
const helmet = require('helmet');
const morgan = require('morgan');
const compression = require('compression');
const rateLimit = require('express-rate-limit');
const path = require('path');
require('dotenv').config();

const logger = require('./utils/logger');
const errorHandler = require('./middleware/errorHandler');
const { collectMetrics, metricsCollector } = require('./middleware/metrics');

const authRoutes = require('./routes/authRoutes');
const korehostRoutes = require('./routes/korehostRoutes');
const dashboardRoutes = require('./routes/dashboardRoutes');
const adminRoutes = require('./routes/adminRoutes');

const app = express();
const PORT = process.env.PORT || 8080;

app.use(helmet({
  contentSecurityPolicy: {
    directives: {
      defaultSrc: ["'self'"],
      styleSrc: ["'self'", "'unsafe-inline'"],
      scriptSrc: ["'self'", "'unsafe-inline'"],
      imgSrc: ["'self'", "data:", "https:"],
    },
  },
}));

app.use(cors({
  origin: process.env.ALLOWED_ORIGINS?.split(',') || ['http://localhost:3000', 'https://cryptohost.korenet.cloud'],
  credentials: true
}));

app.use(compression());

app.use(morgan('combined', {
  stream: {
    write: (message) => logger.info(message.trim())
  }
}));

app.use(express.json({ limit: '10mb' }));
app.use(express.urlencoded({ extended: true, limit: '10mb' }));

app.use(collectMetrics);

app.get('/health', (req, res) => {
  res.status(200).json({
    status: 'healthy',
    timestamp: new Date().toISOString(),
    uptime: process.uptime(),
    version: '1.0.0',
    service: 'cryptohost-service'
  });
});

app.get('/healthz', (req, res) => {
  res.status(200).send('OK');
});

app.get('/metrics', (req, res) => {
  res.json(metricsCollector.getMetrics());
});

const limiter = rateLimit({
  windowMs: 15 * 60 * 1000,
  max: 100,
  message: 'Too many requests from this IP, please try again later.',
  standardHeaders: true,
  legacyHeaders: false,
  skip: (req) => {
    return req.path === '/health' || 
           req.path === '/healthz' || 
           req.path === '/metrics' ||
           (req.headers['user-agent'] || '').startsWith('kube-probe/');
  }
});

app.use('/api/v1/cryptohost', limiter, authRoutes);
app.use('/api/korehost', limiter, korehostRoutes);
app.use('/api/dashboard', dashboardRoutes);
app.use('/api/admin', limiter, adminRoutes);

app.use('/dashboard', express.static(path.join(__dirname, '../dashboard')));

app.get('/', (req, res) => {
  res.sendFile(path.join(__dirname, '../dashboard/index.html'));
});

app.get('/api', (req, res) => {
  res.json({
    service: 'CryptoHost Service',
    version: '7.7.7',
    description: 'SSH CRYPTOHOST with file processing, escrow, and compliance',
    patented_by: 'Livinci Codex • General Benjii • KoreID',
    endpoints: {
      dashboard: '/',
      dashboardApi: '/api/dashboard',
      admin: '/api/admin',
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
