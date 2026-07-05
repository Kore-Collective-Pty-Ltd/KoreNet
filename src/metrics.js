const Prometheus = require('prom-client');

const visibilityWaitTime = new Prometheus.Histogram({
	name: 'kip_visibility_wait_time_seconds',
	help: 'Time taken for visibility workflow',
	labelNames: ['status'],
	buckets: [5, 10, 30, 60, 120],
});

const visibilityErrors = new Prometheus.Counter({
	name: 'kip_visibility_errors_total',
	help: 'Total visibility errors by type',
	labelNames: ['type'],
});

const resyncRuns = new Prometheus.Counter({
	name: 'kip_resync_runs_total',
	help: 'Total resync runs by outcome',
	labelNames: ['outcome'],
});

module.exports = { Prometheus, visibilityWaitTime, visibilityErrors, resyncRuns };

