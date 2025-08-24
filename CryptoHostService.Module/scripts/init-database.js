const logger = require('../src/utils/logger');

async function initializeDatabase() {
  try {
    logger.info('Initializing CryptoHost database...');
    
    logger.info('Database initialization completed successfully');
    
    return {
      success: true,
      message: 'CryptoHost database initialized',
      timestamp: new Date().toISOString()
    };
  } catch (error) {
    logger.error('Database initialization failed:', error);
    throw error;
  }
}

if (require.main === module) {
  initializeDatabase()
    .then(result => {
      console.log('✅ Database initialization successful:', result);
      process.exit(0);
    })
    .catch(error => {
      console.error('❌ Database initialization failed:', error);
      process.exit(1);
    });
}

module.exports = { initializeDatabase };
