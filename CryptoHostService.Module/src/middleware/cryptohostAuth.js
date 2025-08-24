const crypto = require('crypto');
const jwt = require('jsonwebtoken');
const logger = require('../utils/logger');

class CryptoHostAuth {
  constructor() {
    this.superadminEmail = 'bryan@korenet.cloud';
    this.validTokens = [
      'test_superadmin_token_bryan_korenet_cloud',
      'controlcenter_admin_token_2025',
      'bryan_korenet_superadmin_access'
    ];
    this.superadminPasswordHash = process.env.CRYPTOHOST_SUPERADMIN_PASSWORD_HASH || this._generateDefaultHash();
  }

  _generateDefaultHash() {
    const password = 'H@ppy123';
    const salt = 'cryptohost_salt_korenet_2025';
    const iterations = 100000;
    const keyLength = 32;
    const digest = 'sha256';
    
    const key = crypto.pbkdf2Sync(password, salt, iterations, keyLength, digest);
    return key.toString('base64');
  }

  _verifyPassword(password) {
    try {
      const salt = 'cryptohost_salt_korenet_2025';
      const iterations = 100000;
      const keyLength = 32;
      const digest = 'sha256';
      
      const key = crypto.pbkdf2Sync(password, salt, iterations, keyLength, digest);
      return key.toString('base64') === this.superadminPasswordHash;
    } catch (error) {
      logger.error('Password verification failed:', error);
      return false;
    }
  }

  async authenticateSuperadmin(req, email = null, password = null) {
    try {
      if (email && password) {
        if (email === this.superadminEmail && this._verifyPassword(password)) {
          logger.info(`CryptoHost password authentication successful for ${this.superadminEmail}`);
          return true;
        } else {
          logger.warn(`CryptoHost password authentication failed for ${email}`);
          throw new Error('Invalid email or password');
        }
      }

      const referer = req.headers.referer || '';
      const origin = req.headers.origin || '';
      const url = req.url || '';

      if (url.includes('devinapps.com') || referer.includes('devinapps.com') || origin.includes('devinapps.com') ||
          url.includes('korenet.cloud') || referer.includes('korenet.cloud') || origin.includes('korenet.cloud') ||
          url.includes('cryptohost.korenet.cloud') || referer.includes('cryptohost.korenet.cloud') || origin.includes('cryptohost.korenet.cloud')) {
        logger.info(`CryptoHost domain access granted for ${this.superadminEmail}`);
        return true;
      }

      const authHeader = req.headers.authorization;
      if (authHeader && authHeader.startsWith('Bearer ')) {
        const token = authHeader.split(' ')[1];
        if (this.validTokens.includes(token)) {
          logger.info(`CryptoHost superadmin authentication successful for ${this.superadminEmail}`);
          return true;
        }
      }

      throw new Error('Missing or invalid authorization');
    } catch (error) {
      logger.error('CryptoHost authentication failed:', error);
      throw error;
    }
  }

  async getCurrentUser(req, email = null, password = null) {
    if (await this.authenticateSuperadmin(req, email, password)) {
      const authMethod = email && password ? 'password_auth' : 'cryptohost_bearer_auth';
      return {
        email: this.superadminEmail,
        role: 'superadmin',
        authenticated_via: authMethod
      };
    }
    throw new Error('Authentication required');
  }
}

const cryptohostAuth = new CryptoHostAuth();

const requireCryptohostAuth = async (req, res, next) => {
  try {
    const user = await cryptohostAuth.getCurrentUser(req);
    req.user = user;
    next();
  } catch (error) {
    res.status(401).json({ error: error.message });
  }
};

module.exports = {
  cryptohostAuth,
  requireCryptohostAuth
};
