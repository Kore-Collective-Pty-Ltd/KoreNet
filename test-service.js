// Quick test script to verify ledger watcher is working
// Run: node test-service.js

const axios = require('axios');

async function testService() {
  console.log('🧪 Testing KoreNet Ledger Watcher...');
  
  try {
    // Test health endpoint
    console.log('1. Testing health endpoint...');
    const healthResponse = await axios.get('http://localhost:9100/health', { timeout: 5000 });
    console.log('✅ Health check:', healthResponse.status, healthResponse.data.status);
    
    // Test metrics endpoint
    console.log('2. Testing metrics endpoint...');
    const metricsResponse = await axios.get('http://localhost:9100/metrics', { timeout: 5000 });
    console.log('✅ Metrics endpoint:', metricsResponse.status, 'Content-Type:', metricsResponse.headers['content-type']);
    
    // Test config endpoint
    console.log('3. Testing config endpoint...');
    const configResponse = await axios.get('http://localhost:9100/config', { timeout: 5000 });
    console.log('✅ Config endpoint:', configResponse.status, 'Service:', configResponse.data.service);
    
    console.log('\n🎉 All endpoints are working correctly!');
    console.log('💡 The DNS errors you see are expected - they occur because api.korenet.cloud is not accessible from your network');
    console.log('💡 In production with proper network access, these errors will not occur');
    
  } catch (error) {
    if (error.code === 'ECONNREFUSED') {
      console.log('❌ Service is not running on port 9100');
      console.log('💡 Start the service with: node ledger-watcher.js');
    } else {
      console.log('❌ Test failed:', error.message);
    }
  }
}

testService();