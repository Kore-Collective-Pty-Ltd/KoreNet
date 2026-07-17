#!/usr/bin/env node

const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');

console.log('🚀 Bitcoin Service Production Setup');
console.log('===================================');

if (process.env.NODE_ENV !== 'production') {
  console.log('⚠️  Warning: NODE_ENV is not set to production');
  console.log('Set NODE_ENV=production for production deployment');
}

const requiredEnvVars = [
  'DATABASE_URL',
  'BITCOIN_NODE_HOST',
  'BITCOIN_RPC_USER',
  'BITCOIN_RPC_PASSWORD',
  'JWT_SECRET'
];

console.log('\n📋 Checking required environment variables...');
const missingVars = [];

requiredEnvVars.forEach(varName => {
  if (!process.env[varName]) {
    missingVars.push(varName);
    console.log(`❌ Missing: ${varName}`);
  } else {
    console.log(`✅ Found: ${varName}`);
  }
});

if (missingVars.length > 0) {
  console.log('\n⚠️  Missing required environment variables:');
  missingVars.forEach(varName => {
    console.log(`   - ${varName}`);
  });
  console.log('\nPlease set these variables before running in production.');
}

const optionalEnvVars = [
  'CHAINALYSIS_API_KEY',
  'ELLIPTIC_API_KEY',
  'BITGO_ACCESS_TOKEN',
  'BLOCKCYPHER_TOKEN',
  'FIREBLOCKS_API_KEY'
];

console.log('\n📋 Checking optional API keys...');
optionalEnvVars.forEach(varName => {
  if (process.env[varName]) {
    console.log(`✅ Found: ${varName}`);
  } else {
    console.log(`⚠️  Optional: ${varName} (compliance/external API features may be limited)`);
  }
});

console.log('\n🗄️  Testing database connection...');
try {
  const { initializeDatabase } = require('../src/models');
  
  initializeDatabase().then(async (sequelize) => {
    await sequelize.authenticate();
    console.log('✅ Database connection successful');
    await sequelize.close();
  }).catch(error => {
    console.log('❌ Database connection failed:', error.message);
  });
} catch (error) {
  console.log('❌ Database module error:', error.message);
}

console.log('\n₿  Testing Bitcoin node connection...');
try {
  const { BTCService } = require('../src/services/btcService');
  const btcService = new BTCService();
  
  btcService.getNodeStatus().then(status => {
    console.log('✅ Bitcoin node connection successful');
    console.log(`   Status: ${status.status}`);
    console.log(`   Block Height: ${status.blockHeight}`);
  }).catch(error => {
    console.log('❌ Bitcoin node connection failed:', error.message);
    console.log('   Service will fall back to external APIs');
  });
} catch (error) {
  console.log('❌ Bitcoin service module error:', error.message);
}

console.log('\n📝 Setting up logging...');
const logsDir = path.join(__dirname, '..', 'logs');
if (!fs.existsSync(logsDir)) {
  fs.mkdirSync(logsDir, { recursive: true });
  console.log('✅ Logs directory created');
} else {
  console.log('✅ Logs directory exists');
}

console.log('\n💾 Checking disk space...');
try {
  const output = execSync('df -h .', { encoding: 'utf8' });
  console.log(output);
} catch (error) {
  console.log('⚠️  Could not check disk space');
}

console.log('\n🎉 Production setup check complete!');
console.log('\nNext steps:');
console.log('1. Ensure all missing environment variables are set');
console.log('2. Run database initialization: npm run init-db');
console.log('3. Start the service: npm start');
console.log('4. Monitor logs: tail -f logs/bitcoin-service.log');
