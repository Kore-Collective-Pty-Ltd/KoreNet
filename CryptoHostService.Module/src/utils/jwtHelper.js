/**
 * CryptoHost JWT Helper - Production Implementation
 * Integrates with Azure Key Vault for secure JWT secret management
 * 
 * Patented Technology: Livinci Codex • General Benjii • KoreID
 */

const jwt = require('jsonwebtoken');
const { DefaultAzureCredential } = require('@azure/identity');
const { SecretClient } = require('@azure/keyvault-secrets');
const logger = require('./logger');

// Azure Key Vault configuration
const KEY_VAULT_NAME = process.env.AZURE_KEY_VAULT_NAME || 'koreconfigsa';
const KEY_VAULT_URL = process.env.AZURE_KEY_VAULT_URL || `https://${KEY_VAULT_NAME}.vault.azure.net`;
const JWT_SECRET_NAME = process.env.JWT_SECRET_NAME || 'jwt-secret';

// JWT configuration
const JWT_ISSUER = process.env.JWT_ISSUER || 'korenet.cloud';
const JWT_AUDIENCE = process.env.JWT_AUDIENCE || 'api.korenet.cloud';
const TOKEN_EXPIRY_HOURS = parseInt(process.env.JWT_EXPIRY_HOURS || '24', 10);

// Production JWT secret (fallback if Azure Key Vault is unavailable)
const FALLBACK_JWT_SECRET = process.env.JWT_SECRET_KEY || 'KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade';

// Cache for JWT secret
let cachedJwtSecret = null;
let secretCacheExpiry = null;
const SECRET_CACHE_DURATION_MS = 60 * 60 * 1000; // 1 hour

/**
 * Initialize Azure Key Vault client
 */
function getKeyVaultClient() {
  try {
    const credential = new DefaultAzureCredential();
    return new SecretClient(KEY_VAULT_URL, credential);
  } catch (error) {
    logger.warn('Failed to initialize Azure Key Vault client:', error.message);
    return null;
  }
}

/**
 * Fetch JWT secret from Azure Key Vault with caching
 */
async function getJwtSecretFromKeyVault() {
  // Check cache first
  if (cachedJwtSecret && secretCacheExpiry && Date.now() < secretCacheExpiry) {
    return cachedJwtSecret;
  }

  try {
    const client = getKeyVaultClient();
    if (!client) {
      logger.warn('Key Vault client not available, using fallback secret');
      return FALLBACK_JWT_SECRET;
    }

    logger.info(`Fetching JWT secret from Azure Key Vault: ${KEY_VAULT_NAME}`);
    const secret = await client.getSecret(JWT_SECRET_NAME);
    
    if (secret && secret.value) {
      cachedJwtSecret = secret.value;
      secretCacheExpiry = Date.now() + SECRET_CACHE_DURATION_MS;
      logger.info('JWT secret fetched and cached from Azure Key Vault');
      return cachedJwtSecret;
    }

    throw new Error('Secret value is empty');

  } catch (error) {
    logger.warn(`Failed to fetch JWT secret from Key Vault: ${error.message}. Using fallback.`);
    return FALLBACK_JWT_SECRET;
  }
}

/**
 * Get JWT secret synchronously (uses cached value or fallback)
 */
function getJwtSecretSync() {
  if (cachedJwtSecret && secretCacheExpiry && Date.now() < secretCacheExpiry) {
    return cachedJwtSecret;
  }
  return FALLBACK_JWT_SECRET;
}

/**
 * Generate superadmin JWT token with production configuration
 */
async function generateSuperadminTokenAsync() {
  const secret = await getJwtSecretFromKeyVault();
  
  const payload = {
    sub: 'cryptohost-service',
    name: 'CryptoHost Service',
    roles: 'korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access,superadmin,escrow.manage,compliance.validate,koresafe.access',
    iss: JWT_ISSUER,
    aud: JWT_AUDIENCE,
    iat: Math.floor(Date.now() / 1000),
    exp: Math.floor(Date.now() / 1000) + (TOKEN_EXPIRY_HOURS * 60 * 60),
    jti: require('crypto').randomUUID(),
    service: 'cryptohost',
    version: '7.7.7'
  };

  return jwt.sign(payload, secret, { algorithm: 'HS256' });
}

/**
 * Generate superadmin JWT token synchronously (uses cached secret)
 */
function generateSuperadminToken() {
  const secret = getJwtSecretSync();
  
  const payload = {
    sub: 'cryptohost-service',
    name: 'CryptoHost Service',
    roles: 'korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access,superadmin,escrow.manage,compliance.validate,koresafe.access',
    iss: JWT_ISSUER,
    aud: JWT_AUDIENCE,
    iat: Math.floor(Date.now() / 1000),
    exp: Math.floor(Date.now() / 1000) + (TOKEN_EXPIRY_HOURS * 60 * 60),
    jti: require('crypto').randomUUID(),
    service: 'cryptohost',
    version: '7.7.7'
  };

  return jwt.sign(payload, secret, { algorithm: 'HS256' });
}

/**
 * Get Bearer token for API authentication (async version)
 */
async function getBearerTokenAsync() {
  const token = await generateSuperadminTokenAsync();
  return `Bearer ${token}`;
}

/**
 * Get Bearer token for API authentication (sync version)
 */
function getBearerToken() {
  return `Bearer ${generateSuperadminToken()}`;
}

/**
 * Verify JWT token
 */
async function verifyToken(token) {
  try {
    const secret = await getJwtSecretFromKeyVault();
    const decoded = jwt.verify(token, secret, {
      issuer: JWT_ISSUER,
      audience: JWT_AUDIENCE,
      algorithms: ['HS256']
    });
    return { valid: true, decoded };
  } catch (error) {
    logger.warn('Token verification failed:', error.message);
    return { valid: false, error: error.message };
  }
}

/**
 * Verify JWT token synchronously
 */
function verifyTokenSync(token) {
  try {
    const secret = getJwtSecretSync();
    const decoded = jwt.verify(token, secret, {
      issuer: JWT_ISSUER,
      audience: JWT_AUDIENCE,
      algorithms: ['HS256']
    });
    return { valid: true, decoded };
  } catch (error) {
    return { valid: false, error: error.message };
  }
}

/**
 * Initialize JWT helper (pre-fetch secret from Key Vault)
 */
async function initialize() {
  try {
    await getJwtSecretFromKeyVault();
    logger.info('JWT Helper initialized successfully');
    return true;
  } catch (error) {
    logger.warn('JWT Helper initialization with Key Vault failed, using fallback:', error.message);
    return false;
  }
}

/**
 * Clear cached secret (useful for secret rotation)
 */
function clearSecretCache() {
  cachedJwtSecret = null;
  secretCacheExpiry = null;
  logger.info('JWT secret cache cleared');
}

module.exports = {
  initialize,
  generateSuperadminToken,
  generateSuperadminTokenAsync,
  getBearerToken,
  getBearerTokenAsync,
  verifyToken,
  verifyTokenSync,
  getJwtSecretFromKeyVault,
  clearSecretCache,
  JWT_ISSUER,
  JWT_AUDIENCE,
  KEY_VAULT_NAME,
  KEY_VAULT_URL
};
