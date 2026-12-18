const axios = require('axios');
const { getBearerToken } = require('../utils/jwtHelper');
const logger = require('../utils/logger');

const KOREDOCTOR_ENDPOINT = process.env.KOREDOCTOR_ENDPOINT || 'https://koredoctor.korenet.cloud';
const LEDGER_MONITOR_ENDPOINT = process.env.LEDGER_MONITOR_ENDPOINT || 'https://ledger-monitor.korenet.cloud';
const LICK_ORCHESTRATOR_ENDPOINT = process.env.LICK_ORCHESTRATOR_ENDPOINT || 'https://api.korenet.cloud';
const SENTINEL_ENDPOINT = process.env.SENTINEL_ENDPOINT || 'https://sentinel.korenet.cloud';

const TIMEOUT_MS = 30000;

async function runKoreDoctorDiagnosis() {
  try {
    logger.info('Running KoreDoctor system diagnosis...');
    
    const response = await axios.post(
      `${KOREDOCTOR_ENDPOINT}/api/koredoctor/diagnose/system`,
      {},
      {
        headers: {
          'Authorization': getBearerToken(),
          'Content-Type': 'application/json'
        },
        timeout: TIMEOUT_MS
      }
    );

    logger.info('KoreDoctor diagnosis completed successfully');
    
    return {
      success: true,
      service: 'KoreDoctor',
      action: 'System Diagnosis',
      timestamp: new Date().toISOString(),
      data: response.data,
      healthScore: response.data.HealthScore || 'N/A',
      severity: response.data.Severity || 'INFO',
      recommendations: response.data.TreatmentRecommendations || 0
    };
  } catch (error) {
    logger.error('KoreDoctor diagnosis failed:', error.message);
    
    return {
      success: false,
      service: 'KoreDoctor',
      action: 'System Diagnosis',
      timestamp: new Date().toISOString(),
      error: error.message,
      details: error.response?.data || 'Service unavailable'
    };
  }
}

async function triggerLedgerMonitor() {
  try {
    logger.info('Triggering ledger monitor...');
    
    const response = await axios.post(
      `${LEDGER_MONITOR_ENDPOINT}/api/monitor/run`,
      {
        immediate: true,
        comprehensive: true
      },
      {
        headers: {
          'Authorization': getBearerToken(),
          'Content-Type': 'application/json'
        },
        timeout: TIMEOUT_MS
      }
    );

    logger.info('Ledger monitor triggered successfully');
    
    return {
      success: true,
      service: 'Ledger Monitor',
      action: 'Manual Trigger',
      timestamp: new Date().toISOString(),
      data: response.data,
      entriesChecked: response.data.total_entries_checked || 0,
      discrepancies: response.data.discrepancies_found || 0
    };
  } catch (error) {
    logger.error('Ledger monitor trigger failed:', error.message);
    
    if (error.code === 'ECONNREFUSED' || error.code === 'ENOTFOUND') {
      return {
        success: false,
        service: 'Ledger Monitor',
        action: 'Manual Trigger',
        timestamp: new Date().toISOString(),
        error: 'Service not deployed or unavailable',
        details: 'Ledger monitor service may not be deployed yet. Check Kubernetes deployments.',
        fallback: 'CronJob runs automatically every 5 minutes'
      };
    }
    
    return {
      success: false,
      service: 'Ledger Monitor',
      action: 'Manual Trigger',
      timestamp: new Date().toISOString(),
      error: error.message,
      details: error.response?.data || 'Service unavailable'
    };
  }
}

async function runLickRepair() {
  try {
    logger.info('Running LICK universal orchestration health check...');
    
    const response = await axios.get(
      `${LICK_ORCHESTRATOR_ENDPOINT}/api/lick/universal/health`,
      {
        headers: {
          'Authorization': getBearerToken()
        },
        timeout: TIMEOUT_MS
      }
    );

    logger.info('LICK health check completed successfully');
    
    return {
      success: true,
      service: 'LICK Universal Orchestrator',
      action: 'Health Check & Validation',
      timestamp: new Date().toISOString(),
      data: response.data,
      status: 'LICK orchestration services are operational'
    };
  } catch (error) {
    logger.error('LICK repair failed:', error.message);
    
    return {
      success: false,
      service: 'LICK Universal Orchestrator',
      action: 'Health Check & Validation',
      timestamp: new Date().toISOString(),
      error: error.message,
      details: error.response?.data || 'Service unavailable',
      note: 'LICK repair operations require specific vault/card context. Use KoreNet.API endpoints for targeted repairs.'
    };
  }
}

async function activateAutoheal() {
  try {
    logger.info('Activating autoheal system...');
    
    const response = await axios.post(
      `${SENTINEL_ENDPOINT}/api/admin/autoheal/activate`,
      {
        enableSelfHealing: true,
        comprehensive: true
      },
      {
        headers: {
          'Authorization': getBearerToken(),
          'Content-Type': 'application/json'
        },
        timeout: TIMEOUT_MS
      }
    );

    logger.info('Autoheal activated successfully');
    
    return {
      success: true,
      service: 'Sentinel Autoheal',
      action: 'Activation',
      timestamp: new Date().toISOString(),
      data: response.data,
      status: 'Autoheal system activated'
    };
  } catch (error) {
    logger.error('Autoheal activation failed:', error.message);
    
    if (error.code === 'ECONNREFUSED' || error.code === 'ENOTFOUND') {
      return {
        success: false,
        service: 'Sentinel Autoheal',
        action: 'Activation',
        timestamp: new Date().toISOString(),
        error: 'Sentinel service not available',
        details: 'Sentinel API may not be deployed yet. Autoheal runs automatically via Kubernetes CronJobs.',
        fallback: 'KoreDoctor CronJob provides automated healing every 15 minutes'
      };
    }
    
    return {
      success: false,
      service: 'Sentinel Autoheal',
      action: 'Activation',
      timestamp: new Date().toISOString(),
      error: error.message,
      details: error.response?.data || 'Service unavailable'
    };
  }
}

async function getAdminStatus() {
  try {
    const services = [
      { name: 'KoreDoctor', endpoint: `${KOREDOCTOR_ENDPOINT}/api/koredoctor/anomalies` },
      { name: 'LICK Orchestrator', endpoint: `${LICK_ORCHESTRATOR_ENDPOINT}/api/lick/universal/health` },
      { name: 'Sentinel', endpoint: `${SENTINEL_ENDPOINT}/api/admin/service-status` }
    ];

    const statusChecks = await Promise.allSettled(
      services.map(async (service) => {
        try {
          const response = await axios.get(service.endpoint, {
            headers: { 'Authorization': getBearerToken() },
            timeout: 5000
          });
          return {
            service: service.name,
            status: 'online',
            statusCode: response.status
          };
        } catch (error) {
          return {
            service: service.name,
            status: 'offline',
            error: error.message
          };
        }
      })
    );

    return {
      success: true,
      timestamp: new Date().toISOString(),
      services: statusChecks.map(result => result.value || result.reason)
    };
  } catch (error) {
    logger.error('Admin status check failed:', error.message);
    return {
      success: false,
      error: error.message
    };
  }
}

module.exports = {
  runKoreDoctorDiagnosis,
  triggerLedgerMonitor,
  runLickRepair,
  activateAutoheal,
  getAdminStatus
};
