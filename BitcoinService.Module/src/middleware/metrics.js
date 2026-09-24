const prometheus = require('prom-client');

const httpRequestDuration = new prometheus.Histogram({
  name: 'http_request_duration_seconds',
  help: 'Duration of HTTP requests in seconds',
  labelNames: ['method', 'route', 'status_code']
});

const httpRequestTotal = new prometheus.Counter({
  name: 'http_requests_total',
  help: 'Total number of HTTP requests',
  labelNames: ['method', 'route', 'status_code']
});

const bitcoinTransactionsTotal = new prometheus.Counter({
  name: 'bitcoin_transactions_total',
  help: 'Total number of Bitcoin transactions',
  labelNames: ['mode', 'status']
});

const complianceChecksTotal = new prometheus.Counter({
  name: 'compliance_checks_total',
  help: 'Total number of compliance checks',
  labelNames: ['risk_level', 'approved']
});

const bridgeSwapsTotal = new prometheus.Counter({
  name: 'bridge_swaps_total',
  help: 'Total number of bridge swaps',
  labelNames: ['from_asset', 'to_asset', 'status']
});

prometheus.register.registerMetric(httpRequestDuration);
prometheus.register.registerMetric(httpRequestTotal);
prometheus.register.registerMetric(bitcoinTransactionsTotal);
prometheus.register.registerMetric(complianceChecksTotal);
prometheus.register.registerMetric(bridgeSwapsTotal);

const metricsMiddleware = (req, res, next) => {
  const start = Date.now();
  
  res.on('finish', () => {
    const duration = (Date.now() - start) / 1000;
    const route = req.route ? req.route.path : req.path;
    
    httpRequestDuration
      .labels(req.method, route, res.statusCode)
      .observe(duration);
    
    httpRequestTotal
      .labels(req.method, route, res.statusCode)
      .inc();
  });
  
  next();
};

module.exports = { 
  metricsMiddleware,
  bitcoinTransactionsTotal,
  complianceChecksTotal,
  bridgeSwapsTotal,
  prometheus
};
