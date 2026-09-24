// KoreNet Connectivity Test Script
// Run: node test-connectivity.js

const axios = require('axios');
const dns = require('dns').promises;
const { performance } = require('perf_hooks');

// Load environment variables
require('dotenv').config({ path: '.env.production' });

const endpoints = [
  {
    name: 'KoreNet API',
    url: process.env.KORENET_API_ENDPOINT,
    healthPath: '/health'
  },
  {
    name: 'KoreVault Security',
    url: process.env.KOREVAULT_SECURITY_ENDPOINT,
    healthPath: '/health'
  },
  {
    name: 'Livinci API',
    url: process.env.LIVINCI_PENDING_URL || 'https://api.korenet.cloud',
    healthPath: '/health'
  },
  {
    name: 'Alert Manager',
    url: process.env.ALERT_WEBHOOK || 'https://alertmgr.internal',
    healthPath: '/health'
  }
];

async function testDNSResolution(hostname) {
  console.log(`🔍 Testing DNS resolution for: ${hostname}`);
  try {
    const start = performance.now();
    const addresses = await dns.lookup(hostname);
    const duration = performance.now() - start;
    console.log(`✅ DNS resolved: ${hostname} → ${addresses.address} (${duration.toFixed(2)}ms)`);
    return { success: true, address: addresses.address, duration };
  } catch (error) {
    console.log(`❌ DNS resolution failed: ${hostname} - ${error.message}`);
    return { success: false, error: error.message };
  }
}

async function testHTTPConnectivity(endpoint) {
  console.log(`🌐 Testing HTTP connectivity: ${endpoint.name}`);
  
  if (!endpoint.url) {
    console.log(`⚠️ No URL configured for ${endpoint.name}`);
    return { success: false, error: 'No URL configured' };
  }

  try {
    const url = new URL(endpoint.url);
    const testUrl = `${url.protocol}//${url.host}${endpoint.healthPath}`;
    
    const start = performance.now();
    const response = await axios.get(testUrl, {
      timeout: 10000,
      headers: {
        'User-Agent': 'KoreNet-Connectivity-Test/1.0.0',
        'Accept': 'application/json'
      },
      validateStatus: () => true // Accept any status code
    });
    
    const duration = performance.now() - start;
    console.log(`✅ HTTP response: ${endpoint.name} - Status: ${response.status} (${duration.toFixed(2)}ms)`);
    
    return { 
      success: true, 
      status: response.status, 
      duration,
      headers: response.headers['content-type'] || 'unknown'
    };
  } catch (error) {
    console.log(`❌ HTTP connection failed: ${endpoint.name} - ${error.message}`);
    return { success: false, error: error.message };
  }
}

async function testAPIAuthentication() {
  console.log(`🔐 Testing API authentication...`);
  
  if (!process.env.KORENET_API_KEY) {
    console.log(`⚠️ KORENET_API_KEY not configured`);
    return { success: false, error: 'API key not configured' };
  }

  try {
    const apiUrl = `${process.env.KORENET_API_ENDPOINT}/api/auth/validate`;
    const response = await axios.get(apiUrl, {
      timeout: 10000,
      headers: {
        'Authorization': `Bearer ${process.env.KORENET_API_KEY}`,
        'Accept': 'application/json'
      },
      validateStatus: () => true
    });

    if (response.status === 200 || response.status === 401) {
      console.log(`✅ API endpoint reachable - Status: ${response.status}`);
      return { success: true, status: response.status };
    } else {
      console.log(`⚠️ Unexpected API response - Status: ${response.status}`);
      return { success: false, status: response.status };
    }
  } catch (error) {
    console.log(`❌ API authentication test failed: ${error.message}`);
    return { success: false, error: error.message };
  }
}

async function runConnectivityTests() {
  console.log('🚀 KoreNet Ledger Watcher - Connectivity Test');
  console.log('=' .repeat(60));
  console.log(`📅 Test Date: ${new Date().toISOString()}`);
  console.log(`🌍 Environment: ${process.env.NODE_ENV || 'development'}`);
  console.log('');

  const results = {
    dns: {},
    http: {},
    auth: null,
    summary: { passed: 0, failed: 0 }
  };

  // Test DNS resolution for each endpoint
  console.log('🔍 DNS Resolution Tests');
  console.log('-'.repeat(40));
  
  for (const endpoint of endpoints) {
    if (endpoint.url) {
      try {
        const hostname = new URL(endpoint.url).hostname;
        const result = await testDNSResolution(hostname);
        results.dns[endpoint.name] = result;
        
        if (result.success) {
          results.summary.passed++;
        } else {
          results.summary.failed++;
        }
      } catch (error) {
        console.log(`❌ Invalid URL for ${endpoint.name}: ${endpoint.url}`);
        results.dns[endpoint.name] = { success: false, error: 'Invalid URL' };
        results.summary.failed++;
      }
    }
  }

  console.log('');
  console.log('🌐 HTTP Connectivity Tests');
  console.log('-'.repeat(40));

  // Test HTTP connectivity
  for (const endpoint of endpoints) {
    const result = await testHTTPConnectivity(endpoint);
    results.http[endpoint.name] = result;
    
    if (result.success) {
      results.summary.passed++;
    } else {
      results.summary.failed++;
    }
  }

  console.log('');
  console.log('🔐 Authentication Tests');
  console.log('-'.repeat(40));

  // Test API authentication
  results.auth = await testAPIAuthentication();
  if (results.auth.success) {
    results.summary.passed++;
  } else {
    results.summary.failed++;
  }

  // Summary
  console.log('');
  console.log('📊 Test Summary');
  console.log('=' .repeat(60));
  console.log(`✅ Passed: ${results.summary.passed}`);
  console.log(`❌ Failed: ${results.summary.failed}`);
  console.log(`📈 Success Rate: ${((results.summary.passed / (results.summary.passed + results.summary.failed)) * 100).toFixed(1)}%`);

  // Recommendations
  console.log('');
  console.log('💡 Recommendations');
  console.log('-'.repeat(40));

  const failedDNS = Object.entries(results.dns).filter(([_, result]) => !result.success);
  const failedHTTP = Object.entries(results.http).filter(([_, result]) => !result.success);

  if (failedDNS.length > 0) {
    console.log('🔧 DNS Issues Found:');
    failedDNS.forEach(([name, result]) => {
      console.log(`   • ${name}: ${result.error}`);
    });
    console.log('   Solutions:');
    console.log('   - Check if you\'re connected to the KoreNet VPN');
    console.log('   - Verify internal DNS servers are configured');
    console.log('   - Add entries to hosts file if needed');
  }

  if (failedHTTP.length > 0) {
    console.log('🔧 HTTP Issues Found:');
    failedHTTP.forEach(([name, result]) => {
      console.log(`   • ${name}: ${result.error}`);
    });
    console.log('   Solutions:');
    console.log('   - Check firewall settings');
    console.log('   - Verify SSL certificates');
    console.log('   - Confirm services are running');
  }

  if (!results.auth.success) {
    console.log('🔧 Authentication Issues:');
    console.log(`   • ${results.auth.error}`);
    console.log('   Solutions:');
    console.log('   - Verify KORENET_API_KEY is correct');
    console.log('   - Check API key expiration');
    console.log('   - Confirm API endpoint path');
  }

  console.log('');
  console.log('🏁 Test Complete');
  
  return results;
}

// Run the tests
if (require.main === module) {
  runConnectivityTests()
    .then(results => {
      process.exit(results.summary.failed > 0 ? 1 : 0);
    })
    .catch(error => {
      console.error('💥 Test script failed:', error);
      process.exit(1);
    });
}

module.exports = { runConnectivityTests };