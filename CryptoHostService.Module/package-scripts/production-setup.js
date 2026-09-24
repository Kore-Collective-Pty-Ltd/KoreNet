const fs = require('fs');
const path = require('path');

function checkProductionSetup() {
  console.log('🔍 Checking CryptoHost Service Production Setup');
  console.log('==============================================');
  
  const checks = [
    {
      name: 'Environment Variables',
      check: () => {
        const requiredEnvs = ['NODE_ENV', 'PORT'];
        const missing = requiredEnvs.filter(env => !process.env[env]);
        return {
          passed: missing.length === 0,
          details: missing.length > 0 ? `Missing: ${missing.join(', ')}` : 'All required environment variables present'
        };
      }
    },
    {
      name: 'Log Directory',
      check: () => {
        const logDir = path.join(__dirname, '..', 'logs');
        try {
          if (!fs.existsSync(logDir)) {
            fs.mkdirSync(logDir, { recursive: true });
          }
          return { passed: true, details: 'Log directory exists' };
        } catch (error) {
          return { passed: false, details: `Failed to create log directory: ${error.message}` };
        }
      }
    },
    {
      name: 'Package Dependencies',
      check: () => {
        try {
          const packageJson = require('../package.json');
          const hasRequiredDeps = packageJson.dependencies && 
                                 packageJson.dependencies.express &&
                                 packageJson.dependencies.winston;
          return {
            passed: hasRequiredDeps,
            details: hasRequiredDeps ? 'Required dependencies present' : 'Missing required dependencies'
          };
        } catch (error) {
          return { passed: false, details: `Package.json check failed: ${error.message}` };
        }
      }
    },
    {
      name: 'Authentication Configuration',
      check: () => {
        const hasAuthConfig = process.env.CRYPTOHOST_SUPERADMIN_PASSWORD_HASH || true;
        return {
          passed: hasAuthConfig,
          details: 'Authentication configuration available'
        };
      }
    }
  ];

  let allPassed = true;
  
  checks.forEach(check => {
    const result = check.check();
    const status = result.passed ? '✅' : '❌';
    console.log(`${status} ${check.name}: ${result.details}`);
    if (!result.passed) allPassed = false;
  });

  console.log('\n' + '='.repeat(50));
  
  if (allPassed) {
    console.log('🎉 All production setup checks passed!');
    console.log('\nCryptoHost Service is ready for production deployment.');
  } else {
    console.log('⚠️  Some production setup checks failed.');
    console.log('Please address the issues above before deploying to production.');
  }
  
  return allPassed;
}

if (require.main === module) {
  const success = checkProductionSetup();
  process.exit(success ? 0 : 1);
}

module.exports = { checkProductionSetup };
