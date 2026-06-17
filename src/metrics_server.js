require('dotenv').config();
const express = require('express');
const Prometheus = require('prom-client');

const registry = new Prometheus.Registry();
Prometheus.collectDefaultMetrics({ register: registry });

const visibilityWaitTime = new Prometheus.Histogram({
  name: 'kip_visibility_wait_time_seconds',
  help: 'Time taken for visibility workflow',
  labelNames: ['status'],
  buckets: [5, 10, 30, 60, 120]
});
const visibilityErrors = new Prometheus.Counter({
  name: 'kip_visibility_errors_total',
  help: 'Total visibility errors by type',
  labelNames: ['type']
});
const resyncRuns = new Prometheus.Counter({
  name: 'kip_resync_runs_total',
  help: 'Total resync runs by outcome',
  labelNames: ['outcome']
});
registry.registerMetric(visibilityWaitTime);
registry.registerMetric(visibilityErrors);
registry.registerMetric(resyncRuns);

// Export metrics for reuse
module.exports.metrics = { visibilityWaitTime, visibilityErrors, resyncRuns, registry };

if (require.main === module) {
  const app = express();
  const port = parseInt(process.env.METRICS_PORT || '9464', 10);
  
  app.get('/metrics', async (_req, res) => {
    res.set('Content-Type', registry.contentType);
    res.end(await registry.metrics());
  });
  
  app.get('/health', (req, res) => {
    res.status(200).json({ status: 'healthy', timestamp: new Date().toISOString() });
  });
  
  app.listen(port, '0.0.0.0', () => {
    console.log(`Metrics server listening on port ${port}`);
    console.log(`Health check: http://localhost:${port}/health`);
    console.log(`Metrics: http://localhost:${port}/metrics`);
  });
}
