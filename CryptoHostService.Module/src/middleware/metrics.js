const logger = require('../utils/logger');

class MetricsCollector {
  constructor() {
    this.metrics = {
      requests: 0,
      errors: 0,
      responseTime: [],
      fileUploads: 0,
      decryptions: 0,
      escrowContracts: 0,
      complianceReports: 0
    };
  }

  collectRequestMetrics() {
    return (req, res, next) => {
      const startTime = Date.now();
      
      this.metrics.requests++;
      
      res.on('finish', () => {
        const responseTime = Date.now() - startTime;
        this.metrics.responseTime.push(responseTime);
        
        if (this.metrics.responseTime.length > 1000) {
          this.metrics.responseTime = this.metrics.responseTime.slice(-500);
        }
        
        if (res.statusCode >= 400) {
          this.metrics.errors++;
        }
        
        if (req.path.includes('/upload')) {
          this.metrics.fileUploads++;
        } else if (req.path.includes('/decrypt')) {
          this.metrics.decryptions++;
        } else if (req.path.includes('/escrow')) {
          this.metrics.escrowContracts++;
        } else if (req.path.includes('/compliance')) {
          this.metrics.complianceReports++;
        }
        
        logger.info('Request completed:', {
          method: req.method,
          path: req.path,
          statusCode: res.statusCode,
          responseTime: responseTime,
          userAgent: req.get('User-Agent')
        });
      });
      
      next();
    };
  }

  getMetrics() {
    const avgResponseTime = this.metrics.responseTime.length > 0
      ? this.metrics.responseTime.reduce((a, b) => a + b, 0) / this.metrics.responseTime.length
      : 0;

    return {
      ...this.metrics,
      averageResponseTime: Math.round(avgResponseTime),
      uptime: process.uptime(),
      timestamp: new Date().toISOString()
    };
  }

  resetMetrics() {
    this.metrics = {
      requests: 0,
      errors: 0,
      responseTime: [],
      fileUploads: 0,
      decryptions: 0,
      escrowContracts: 0,
      complianceReports: 0
    };
  }
}

const metricsCollector = new MetricsCollector();

module.exports = {
  metricsCollector,
  collectMetrics: metricsCollector.collectRequestMetrics()
};
