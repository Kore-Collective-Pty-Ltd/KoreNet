const axios = require('axios');
const { getBearerToken } = require('../utils/jwtHelper');
const logger = require('../utils/logger');

const SERVICE_ENDPOINTS = {
  koreid: 'https://koreid.korenet.cloud',
  paylockx: 'https://paylockx-api.korenet.cloud',
  vault: 'https://korevault.korenet.cloud',
  escrow: 'https://escrow.korenet.cloud',
  router: 'https://korerouter.korenet.cloud',
  oracle: 'https://koreoracle.korenet.cloud',
  pulse: 'https://korepulse.korenet.cloud',
  guard: 'https://koreguard.korenet.cloud',
  settlement: 'https://koresettlement.korenet.cloud',
  mesh: 'https://koremesh.korenet.cloud',
  api: 'https://api.korenet.cloud'
};

const BLOCKCHAIN_ENDPOINTS = {
  bitcoin: 'https://bitcoin.korenet.cloud',
  ethereum: 'https://ethereum.korenet.cloud',
  tron: 'https://tron.korenet.cloud',
  polygon: 'https://polygon.korenet.cloud',
  bsc: 'https://bsc.korenet.cloud',
  arbitrum: 'https://arbitrum.korenet.cloud',
  avalanche: 'https://avalanche.korenet.cloud',
  solana: 'https://solana.korenet.cloud'
};

async function fetchServiceHealth(serviceName, endpoint) {
  try {
    // /health is public; sending a privileged service token to 10 hosts needlessly exposes it.
    const response = await axios.get(`${endpoint}/health`, {
      headers: {
        'X-KoreNet-Client': 'cryptohost-dashboard/v7.7.7'
      },
      timeout: 5000,
      validateStatus: () => true // Accept any status code
    });

    return {
      service: serviceName,
      status: response.status === 200 ? 'online' : 'degraded',
      statusCode: response.status,
      data: response.data || null,
      timestamp: new Date().toISOString()
    };
  } catch (error) {
    logger.warn(`Failed to fetch health for ${serviceName}: ${error.message}`);
    return {
      service: serviceName,
      status: 'offline',
      error: error.message,
      timestamp: new Date().toISOString()
    };
  }
}

async function getCoreModulesStatus() {
  const services = [
    { name: 'KoreID', key: 'koreid' },
    { name: 'PayLockX', key: 'paylockx' },
    { name: 'Vault', key: 'vault' },
    { name: 'Escrow', key: 'escrow' },
    { name: 'KoreRouter', key: 'router' },
    { name: 'KoreOracle', key: 'oracle' },
    { name: 'KorePulse', key: 'pulse' },
    { name: 'KoreGuard', key: 'guard' },
    { name: 'KoreSettlement', key: 'settlement' },
    { name: 'KoreMesh', key: 'mesh' }
  ];

  const results = await Promise.all(
    services.map(({ name, key }) => 
      fetchServiceHealth(name, SERVICE_ENDPOINTS[key])
    )
  );

  return {
    modules: results,
    summary: {
      total: results.length,
      online: results.filter(r => r.status === 'online').length,
      degraded: results.filter(r => r.status === 'degraded').length,
      offline: results.filter(r => r.status === 'offline').length
    },
    timestamp: new Date().toISOString()
  };
}

async function getBlockchainStatus() {
  const blockchains = Object.keys(BLOCKCHAIN_ENDPOINTS);

  const results = await Promise.all(
    blockchains.map(chain => 
      fetchServiceHealth(chain, BLOCKCHAIN_ENDPOINTS[chain])
    )
  );

  return {
    blockchains: results,
    summary: {
      total: results.length,
      synced: results.filter(r => r.status === 'online').length,
      syncing: results.filter(r => r.status === 'degraded').length,
      offline: results.filter(r => r.status === 'offline').length
    },
    timestamp: new Date().toISOString()
  };
}

async function getKoreIDMetrics() {
  try {
    const response = await axios.get(`${SERVICE_ENDPOINTS.koreid}/api/metrics`, {
      headers: {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-dashboard/v7.7.7'
      },
      timeout: 5000
    });

    return {
      status: 'success',
      data: response.data,
      timestamp: new Date().toISOString()
    };
  } catch (error) {
    logger.warn(`Failed to fetch KoreID metrics: ${error.message}`);
    return {
      status: 'error',
      error: error.message,
      fallback: {
        activeIdentities: 'N/A',
        biometricAuth: 'ACTIVE'
      },
      timestamp: new Date().toISOString()
    };
  }
}

async function getVaultMetrics() {
  try {
    const response = await axios.get(`${SERVICE_ENDPOINTS.vault}/api/vaults/summary`, {
      headers: {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-dashboard/v7.7.7'
      },
      timeout: 5000
    });

    return {
      status: 'success',
      data: response.data,
      timestamp: new Date().toISOString()
    };
  } catch (error) {
    logger.warn(`Failed to fetch vault metrics: ${error.message}`);
    return {
      status: 'error',
      error: error.message,
      fallback: {
        totalVaults: 'N/A',
        totalBalance: 'N/A'
      },
      timestamp: new Date().toISOString()
    };
  }
}

async function getEscrowMetrics() {
  try {
    const response = await axios.get(`${SERVICE_ENDPOINTS.escrow}/api/escrow/summary`, {
      headers: {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-dashboard/v7.7.7'
      },
      timeout: 5000
    });

    return {
      status: 'success',
      data: response.data,
      timestamp: new Date().toISOString()
    };
  } catch (error) {
    logger.warn(`Failed to fetch escrow metrics: ${error.message}`);
    return {
      status: 'error',
      error: error.message,
      fallback: {
        activeEscrows: 'N/A',
        lockedValue: 'N/A'
      },
      timestamp: new Date().toISOString()
    };
  }
}

async function getRouterMetrics() {
  try {
    const response = await axios.get(`${SERVICE_ENDPOINTS.router}/api/router/metrics`, {
      headers: {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-dashboard/v7.7.7'
      },
      timeout: 5000
    });

    return {
      status: 'success',
      data: response.data,
      timestamp: new Date().toISOString()
    };
  } catch (error) {
    logger.warn(`Failed to fetch router metrics: ${error.message}`);
    return {
      status: 'error',
      error: error.message,
      fallback: {
        activeRoutes: 'N/A',
        throughput: 'N/A'
      },
      timestamp: new Date().toISOString()
    };
  }
}

async function getOracleMetrics() {
  try {
    const response = await axios.get(`${SERVICE_ENDPOINTS.oracle}/api/oracle/feeds`, {
      headers: {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-dashboard/v7.7.7'
      },
      timeout: 5000
    });

    return {
      status: 'success',
      data: response.data,
      timestamp: new Date().toISOString()
    };
  } catch (error) {
    logger.warn(`Failed to fetch oracle metrics: ${error.message}`);
    return {
      status: 'error',
      error: error.message,
      fallback: {
        priceFeeds: 'N/A',
        lastUpdate: 'N/A'
      },
      timestamp: new Date().toISOString()
    };
  }
}

async function getPulseMetrics() {
  try {
    const response = await axios.get(`${SERVICE_ENDPOINTS.pulse}/api/pulse/status`, {
      headers: {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-dashboard/v7.7.7'
      },
      timeout: 5000
    });

    return {
      status: 'success',
      data: response.data,
      timestamp: new Date().toISOString()
    };
  } catch (error) {
    logger.warn(`Failed to fetch pulse metrics: ${error.message}`);
    return {
      status: 'error',
      error: error.message,
      fallback: {
        monitoredServices: 'N/A',
        healthScore: 'N/A'
      },
      timestamp: new Date().toISOString()
    };
  }
}

async function getGuardMetrics() {
  try {
    const response = await axios.get(`${SERVICE_ENDPOINTS.guard}/api/guard/metrics`, {
      headers: {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-dashboard/v7.7.7'
      },
      timeout: 5000
    });

    return {
      status: 'success',
      data: response.data,
      timestamp: new Date().toISOString()
    };
  } catch (error) {
    logger.warn(`Failed to fetch guard metrics: ${error.message}`);
    return {
      status: 'error',
      error: error.message,
      fallback: {
        threatsBlocked: 'N/A',
        securityLevel: 'MILITARY-GRADE'
      },
      timestamp: new Date().toISOString()
    };
  }
}

async function getSettlementMetrics() {
  try {
    const response = await axios.get(`${SERVICE_ENDPOINTS.settlement}/api/settlement/status`, {
      headers: {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-dashboard/v7.7.7'
      },
      timeout: 5000
    });

    return {
      status: 'success',
      data: response.data,
      timestamp: new Date().toISOString()
    };
  } catch (error) {
    logger.warn(`Failed to fetch settlement metrics: ${error.message}`);
    return {
      status: 'error',
      error: error.message,
      fallback: {
        pendingSettlements: 'N/A',
        settlementMode: '9-STEP ENTRY'
      },
      timestamp: new Date().toISOString()
    };
  }
}

async function getMeshMetrics() {
  try {
    const response = await axios.get(`${SERVICE_ENDPOINTS.mesh}/api/mesh/status`, {
      headers: {
        'Authorization': getBearerToken(),
        'X-KoreNet-Client': 'cryptohost-dashboard/v7.7.7'
      },
      timeout: 5000
    });

    return {
      status: 'success',
      data: response.data,
      timestamp: new Date().toISOString()
    };
  } catch (error) {
    logger.warn(`Failed to fetch mesh metrics: ${error.message}`);
    return {
      status: 'error',
      error: error.message,
      fallback: {
        connectedNodes: 'N/A',
        networkHealth: 'N/A'
      },
      timestamp: new Date().toISOString()
    };
  }
}

async function getUniversalServicesStatus() {
  const services = [
    { name: 'Fabric Data', endpoint: 'https://fabric.korenet.cloud' },
    { name: 'KoreBridge', endpoint: 'https://bridge.korenet.cloud' },
    { name: 'KoreTreasury', endpoint: 'https://treasury.korenet.cloud' },
    { name: 'Watchdog', endpoint: 'https://watchdog.korenet.cloud' },
    { name: 'KoreDoctor', endpoint: 'https://doctor.korenet.cloud' },
    { name: 'KoreQuest', endpoint: 'https://quest.korenet.cloud' },
    { name: 'KoreHQ', endpoint: 'https://hq.korenet.cloud' },
    { name: 'KoreNation', endpoint: 'https://nation.korenet.cloud' },
    { name: 'KoreNow', endpoint: 'https://now.korenet.cloud' },
    { name: 'KoreSafe', endpoint: 'https://safe.korenet.cloud' },
    { name: 'Sentinel', endpoint: 'https://sentinel.korenet.cloud' },
    { name: 'Stripe', endpoint: 'https://stripe.korenet.cloud' },
    { name: 'Wise', endpoint: 'https://wise.korenet.cloud' },
    { name: 'AtomicSwap', endpoint: 'https://atomicswap.korenet.cloud' },
    { name: 'Smart Contracts', endpoint: 'https://contracts.korenet.cloud' },
    { name: 'Governance', endpoint: 'https://governance.korenet.cloud' }
  ];

  const results = await Promise.all(
    services.map(({ name, endpoint }) => 
      fetchServiceHealth(name, endpoint)
    )
  );

  return {
    services: results,
    summary: {
      total: results.length,
      online: results.filter(r => r.status === 'online').length,
      degraded: results.filter(r => r.status === 'degraded').length,
      offline: results.filter(r => r.status === 'offline').length
    },
    timestamp: new Date().toISOString()
  };
}

module.exports = {
  getCoreModulesStatus,
  getBlockchainStatus,
  getKoreIDMetrics,
  getVaultMetrics,
  getEscrowMetrics,
  getRouterMetrics,
  getOracleMetrics,
  getPulseMetrics,
  getGuardMetrics,
  getSettlementMetrics,
  getMeshMetrics,
  getUniversalServicesStatus
};
